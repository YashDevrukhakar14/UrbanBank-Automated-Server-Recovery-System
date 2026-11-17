"""Overview aggregation for the command centre and the global search."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import case, func, or_, select

from app.models import (
    Alert,
    Branch,
    Incident,
    IncidentEvent,
    MetricHourly,
    MetricSample,
    RecoveryExecution,
    Runbook,
    Server,
)
from app.models.enums import OPEN_INCIDENT_STATUSES, AlertStatus
from app.modules.auth.deps import CurrentUser, DbSession
from app.modules.incidents.service import SEVERITY_ORDER
from app.modules.inventory import service as inventory
from app.modules.inventory.service import ratio
from app.modules.settings import service as settings_service

router = APIRouter(tags=["dashboard"])
OPEN = [s.value for s in OPEN_INCIDENT_STATUSES]


def worker_state(heartbeat: dict | None, interval: float) -> dict:
    if not heartbeat:
        return {"status": "unknown", "last_cycle_at": None, "age_seconds": None}
    at = datetime.fromisoformat(heartbeat["at"])
    age = (datetime.now(UTC) - at).total_seconds()
    status = "paused" if heartbeat.get("paused") else ("running" if age < max(30, interval * 4) else "stale")
    return {"status": status, "last_cycle_at": at, "age_seconds": round(age, 1),
            "cycle_ms": heartbeat.get("cycle_ms"), "servers": heartbeat.get("servers")}


@router.get("/dashboard/overview")
async def overview(_: CurrentUser, db: DbSession) -> dict:
    from app.core.config import get_settings

    now = datetime.now(UTC)
    branches = await inventory.list_branches(db, q=None, region=None, status=None)
    server_counts = dict((await db.execute(select(Server.status, func.count()).group_by(Server.status))).all())

    open_rows = (await db.execute(
        select(Incident, Server.hostname, Branch.code)
        .join(Server, Server.id == Incident.server_id).join(Branch, Branch.id == Server.branch_id)
        .where(Incident.status.in_(OPEN)).order_by(SEVERITY_ORDER.desc(), Incident.detected_at.desc()).limit(8)
    )).all()
    open_by_severity = dict((await db.execute(
        select(Incident.severity, func.count()).where(Incident.status.in_(OPEN)).group_by(Incident.severity)
    )).all())
    firing_alerts = (await db.execute(
        select(func.count()).where(Alert.status == AlertStatus.firing.value))).scalar_one()

    avail = (await db.execute(
        select(func.sum(MetricHourly.available_samples), func.sum(MetricHourly.samples))
        .where(MetricHourly.hour >= now - timedelta(hours=24))
    )).one()

    week_ago = now - timedelta(days=7)
    trend_rows = (await db.execute(
        select(Incident.detected_at, Incident.severity).where(Incident.detected_at >= week_ago).limit(10_000)
    )).all()
    days = [(week_ago + timedelta(days=i)).date().isoformat() for i in range(1, 8)]
    trend = {d: {"critical": 0, "high": 0, "other": 0} for d in days}
    for detected_at, severity in trend_rows:
        d = detected_at.date().isoformat()
        if d in trend:
            trend[d][severity if severity in ("critical", "high") else "other"] += 1

    events = (await db.execute(
        select(IncidentEvent, Incident.id, Incident.severity, Incident.title)
        .join(Incident, Incident.id == IncidentEvent.incident_id)
        .where(IncidentEvent.kind.in_(["detected", "recovery_succeeded", "recovery_failed", "escalated",
                                       "status_changed", "acknowledged", "conditions_cleared"]))
        .order_by(IncidentEvent.created_at.desc(), IncidentEvent.id.desc()).limit(14)
    )).all()

    executions = (await db.execute(
        select(RecoveryExecution, Runbook.name, Server.hostname)
        .join(Runbook, Runbook.id == RecoveryExecution.runbook_id)
        .join(Server, Server.id == RecoveryExecution.server_id)
        .order_by(RecoveryExecution.queued_at.desc()).limit(6)
    )).all()

    latest_id = (select(MetricSample.id).where(MetricSample.server_id == Server.id)
                 .order_by(MetricSample.recorded_at.desc(), MetricSample.id.desc()).limit(1)
                 .correlate(Server).scalar_subquery())
    latest = (await db.execute(
        select(Server.id, Server.hostname, MetricSample.cpu_percent, MetricSample.memory_percent,
               MetricSample.disk_percent).join(MetricSample, MetricSample.id == latest_id)
    )).all()
    with_data = [r for r in latest if r.cpu_percent is not None]

    def avg(attr: str):
        values = [getattr(r, attr) for r in with_data]
        return round(sum(values) / len(values), 1) if values else None

    hottest = sorted(with_data, key=lambda r: max(r.cpu_percent, r.memory_percent, r.disk_percent), reverse=True)[:5]

    heartbeat = await settings_service.get_value(db, settings_service.WORKER_HEARTBEAT_KEY)
    unavailable = server_counts.get("unavailable", 0)
    degraded = server_counts.get("degraded", 0)
    critical_open = open_by_severity.get("critical", 0)
    overall = "outage" if unavailable or critical_open else ("degraded" if degraded else "operational")

    return {
        "generated_at": now,
        "overall_status": overall,
        "worker": worker_state(heartbeat, get_settings().monitor_interval_seconds),
        "servers": {"total": sum(server_counts.values()), "healthy": server_counts.get("healthy", 0),
                    "degraded": degraded, "unavailable": unavailable},
        "branches": {
            "total": len(branches),
            "healthy": sum(1 for b in branches if b.status == "healthy"),
            "degraded": sum(1 for b in branches if b.status == "degraded"),
            "unavailable": sum(1 for b in branches if b.status == "unavailable"),
            "items": [b.model_dump() for b in branches],
        },
        "incidents": {
            "open": sum(open_by_severity.values()),
            "open_by_severity": open_by_severity,
            "items": [{"id": i.id, "reference": i.reference, "title": i.title, "severity": i.severity,
                       "status": i.status, "hostname": host, "branch_code": code, "detected_at": i.detected_at,
                       "escalated": i.escalated} for i, host, code in open_rows],
            "trend_7d": [{"day": d, **trend[d]} for d in days],
        },
        "alerts_firing": firing_alerts,
        "availability_24h": ratio(avail[0], avail[1]),
        "utilization": {"cpu": avg("cpu_percent"), "memory": avg("memory_percent"), "disk": avg("disk_percent"),
                        "hottest": [{"server_id": r.id, "hostname": r.hostname, "cpu": r.cpu_percent,
                                     "memory": r.memory_percent, "disk": r.disk_percent} for r in hottest]},
        "events": [{"id": e.id, "incident_id": iid, "reference": f"INC-{iid:05d}", "severity": sev,
                    "incident_title": title, "kind": e.kind, "message": e.message, "created_at": e.created_at}
                   for e, iid, sev, title in events],
        "recovery": [{"id": e.id, "incident_id": e.incident_id, "runbook": name, "hostname": host,
                      "status": e.status, "attempt": e.attempt, "queued_at": e.queued_at,
                      "finished_at": e.finished_at} for e, name, host in executions],
    }


@router.get("/search")
async def search(_: CurrentUser, db: DbSession, q: Annotated[str, Query(min_length=1, max_length=80)]) -> dict:
    like = f"%{q.lower()}%"
    branches = (await db.execute(
        select(Branch.id, Branch.code, Branch.name, Branch.city)
        .where(or_(Branch.name.ilike(like), Branch.code.ilike(like), Branch.city.ilike(like))).limit(6)
    )).all()
    servers = (await db.execute(
        select(Server.id, Server.hostname, Server.ip_address, Server.status)
        .where(or_(Server.hostname.ilike(like), Server.ip_address.ilike(like))).limit(6)
    )).all()
    from app.modules.incidents.service import parse_reference

    ref = parse_reference(q)
    inc_filter = [Incident.title.ilike(like)]
    if ref is not None:
        inc_filter.append(Incident.id == ref)
    incidents = (await db.execute(
        select(Incident.id, Incident.title, Incident.severity, Incident.status)
        .where(or_(*inc_filter)).order_by(case((Incident.status.in_(OPEN), 0), else_=1), Incident.id.desc()).limit(6)
    )).all()
    return {
        "branches": [{"id": r.id, "code": r.code, "name": r.name, "city": r.city} for r in branches],
        "servers": [{"id": r.id, "hostname": r.hostname, "ip_address": r.ip_address, "status": r.status}
                    for r in servers],
        "incidents": [{"id": r.id, "reference": f"INC-{r.id:05d}", "title": r.title, "severity": r.severity,
                       "status": r.status} for r in incidents],
    }
