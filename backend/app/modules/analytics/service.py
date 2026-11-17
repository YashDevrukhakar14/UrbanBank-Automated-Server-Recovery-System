"""Reliability analytics with explicit windows and denominators.

Definitions (also in TECHNICAL_DECISIONS.md §6):

* availability = sum(available_samples) / sum(samples) over hourly rollups whose
  hour starts inside the window. Ratios are combined by summing numerators and
  denominators, never by averaging percentages. No samples -> ``None``.
* MTTD = mean(detected_at - onset_at) over incidents *detected* in the window.
* MTTR = mean(resolved_at - detected_at) over incidents *resolved* in the window.
* recovery success rate = succeeded / (succeeded + failed + timed_out) over
  executions *finished* in the window (cancelled executions excluded).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Branch, Incident, MetricHourly, RecoveryExecution, Server
from app.models.enums import IncidentCategory, Severity
from app.modules.inventory.service import ratio

WINDOWS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
MAX_INCIDENT_ROWS = 20_000


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _days(since: datetime, now: datetime) -> list[str]:
    day = since.date()
    out = []
    while day <= now.date():
        out.append(day.isoformat())
        day += timedelta(days=1)
    return out


async def summary(session: AsyncSession, window: str) -> dict:
    now = datetime.now(UTC)
    since = now - WINDOWS[window]

    # --- availability -----------------------------------------------------------------
    hourly_rows = (await session.execute(
        select(MetricHourly.hour, func.sum(MetricHourly.available_samples), func.sum(MetricHourly.samples))
        .where(MetricHourly.hour >= since).group_by(MetricHourly.hour)
    )).all()
    total_available = sum(int(a or 0) for _, a, _ in hourly_rows)
    total_samples = sum(int(t or 0) for _, _, t in hourly_rows)
    by_day: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for hour, available, samples in hourly_rows:
        bucket = by_day[hour.date().isoformat()]
        bucket[0] += int(available or 0)
        bucket[1] += int(samples or 0)

    branch_rows = (await session.execute(
        select(Branch.id, Branch.code, Branch.name, func.sum(MetricHourly.available_samples),
               func.sum(MetricHourly.samples))
        .join(Server, Server.branch_id == Branch.id).join(MetricHourly, MetricHourly.server_id == Server.id)
        .where(MetricHourly.hour >= since).group_by(Branch.id, Branch.code, Branch.name)
    )).all()
    branch_availability = sorted(
        ({"branch_id": bid, "code": code, "name": name, "availability": ratio(a, t), "samples": int(t or 0)}
         for bid, code, name, a, t in branch_rows),
        key=lambda r: (r["availability"] if r["availability"] is not None else 2),
    )

    server_rows = (await session.execute(
        select(Server.id, Server.hostname, func.sum(MetricHourly.available_samples), func.sum(MetricHourly.samples))
        .join(MetricHourly, MetricHourly.server_id == Server.id).where(MetricHourly.hour >= since)
        .group_by(Server.id, Server.hostname)
    )).all()
    worst_servers = sorted(
        ({"server_id": sid, "hostname": host, "availability": ratio(a, t)} for sid, host, a, t in server_rows
         if t), key=lambda r: r["availability"],
    )[:8]

    # --- incidents --------------------------------------------------------------------
    detected = (await session.execute(
        select(Incident.onset_at, Incident.detected_at, Incident.severity, Incident.category, Incident.origin)
        .where(Incident.detected_at >= since).limit(MAX_INCIDENT_ROWS)
    )).all()
    resolved = (await session.execute(
        select(Incident.detected_at, Incident.resolved_at, Incident.resolved_by_recovery)
        .where(Incident.resolved_at.is_not(None), Incident.resolved_at >= since).limit(MAX_INCIDENT_ROWS)
    )).all()

    mttd = _mean([(d - o).total_seconds() for o, d, *_ in detected])
    mttr = _mean([(r - d).total_seconds() for d, r, _ in resolved])
    mttr_recovery = _mean([(r - d).total_seconds() for d, r, via in resolved if via])

    severity_counts = {s.value: 0 for s in Severity}
    category_counts = {c.value: 0 for c in IncidentCategory}
    origins: dict[str, int] = defaultdict(int)
    days = _days(since, now)
    trend = {d: {s.value: 0 for s in Severity} for d in days}
    for _onset, detected_at, severity, category, origin in detected:
        severity_counts[severity] += 1
        category_counts[category] += 1
        origins[origin] += 1
        day = detected_at.date().isoformat()
        if day in trend:
            trend[day][severity] += 1

    # --- recovery ---------------------------------------------------------------------
    exec_rows = (await session.execute(
        select(RecoveryExecution.status, RecoveryExecution.attempt, func.count())
        .where(RecoveryExecution.finished_at >= since,
               RecoveryExecution.status.in_(["succeeded", "failed", "timed_out"]))
        .group_by(RecoveryExecution.status, RecoveryExecution.attempt)
    )).all()
    attempts_total = sum(c for _, _, c in exec_rows)
    attempts_ok = sum(c for s, _, c in exec_rows if s == "succeeded")
    first_attempt = [(s, c) for s, a, c in exec_rows if a == 1]
    first_total = sum(c for _, c in first_attempt)
    first_ok = sum(c for s, c in first_attempt if s == "succeeded")

    return {
        "window": window,
        "from": since,
        "to": now,
        "availability": {
            "overall": ratio(total_available, total_samples),
            "available_samples": total_available,
            "total_samples": total_samples,
            "daily": [{"day": d, "availability": ratio(*by_day[d]) if d in by_day else None} for d in days],
            "by_branch": branch_availability,
            "worst_servers": worst_servers,
        },
        "incidents": {
            "detected": len(detected),
            "resolved": len(resolved),
            "by_severity": severity_counts,
            "by_category": category_counts,
            "trend": [{"day": d, **trend[d]} for d in days],
            "origin": dict(origins),
        },
        "mttd_seconds": mttd,
        "mttr_seconds": mttr,
        "mttr_recovery_seconds": mttr_recovery,
        "recovery": {
            "attempts": attempts_total,
            "succeeded": attempts_ok,
            "success_rate": round(attempts_ok / attempts_total, 4) if attempts_total else None,
            "first_attempt_success_rate": round(first_ok / first_total, 4) if first_total else None,
        },
        "definitions": {
            "availability": "available samples / total samples (heartbeat, health check and primary service all OK)",
            "mttd": "mean(detected_at - onset_at) for incidents detected in window",
            "mttr": "mean(resolved_at - detected_at) for incidents resolved in window",
            "recovery_success_rate": "succeeded / finished executions (excl. cancelled) in window",
        },
    }
