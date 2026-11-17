"""Monitoring cycle: OBSERVE -> DETECT.

One cycle: collect a probe from every server, persist raw samples and hourly
rollups, evaluate alert rules with deduplication, derive server status and
open/group incidents. Runs only in the worker process.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import (
    Alert,
    AlertRule,
    AuditEvent,
    Branch,
    FaultInjection,
    Incident,
    IncidentEvent,
    MetricHourly,
    MetricSample,
    RecoveryExecution,
    Runbook,
    Server,
)
from app.models.enums import (
    OPEN_INCIDENT_STATUSES,
    SEVERITY_RANK,
    AlertStatus,
    ExecutionStatus,
    ExecutionTrigger,
    FaultStatus,
    IncidentCategory,
    IncidentStatus,
    ServerStatus,
    Severity,
)
from app.modules.audit import service as audit
from app.modules.incidents import service as incidents
from app.modules.monitoring.generator import ActiveFault, Probe, generate, tick_for
from app.modules.monitoring.rules import RuleSpec, breaches, describe, is_firing, metric_value
from app.modules.settings import service as settings_service
from app.observability import metrics as prom

logger = logging.getLogger("urbanbank.monitoring")

UNAVAILABLE_CATEGORIES = {
    IncidentCategory.server_crash.value,
    IncidentCategory.service_unavailable.value,
    IncidentCategory.network_connectivity.value,
}
HISTORY_LEN = 10


@dataclass
class CycleReport:
    at: datetime
    servers: int = 0
    alerts_opened: int = 0
    alerts_resolved: int = 0
    incidents_opened: list[int] = field(default_factory=list)
    auto_recoveries: int = 0
    duration_ms: float = 0.0
    skipped: str | None = None


def hour_floor(at: datetime) -> datetime:
    return at.replace(minute=0, second=0, microsecond=0)


def derive_server_status(firing: list[tuple[str, str]]) -> str:
    """firing: (severity, category) of firing alerts on the server."""
    if not firing:
        return ServerStatus.healthy.value
    for severity, category in firing:
        if severity == Severity.critical.value and category in UNAVAILABLE_CATEGORIES:
            return ServerStatus.unavailable.value
    if any(SEVERITY_RANK[s] >= SEVERITY_RANK[Severity.medium.value] for s, _ in firing):
        return ServerStatus.degraded.value
    return ServerStatus.healthy.value


def rule_spec(rule: AlertRule) -> RuleSpec:
    return RuleSpec(rule.id, rule.key, rule.name, rule.metric, rule.operator, rule.threshold,
                    rule.consecutive_samples, rule.severity, rule.category)


async def upsert_hourly(session: AsyncSession, rows: list[dict]) -> None:
    if not rows:
        return
    dialect = session.bind.dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as dialect_insert

        greatest = func.greatest
    else:
        from sqlalchemy.dialects.sqlite import insert as dialect_insert

        greatest = func.max
    stmt = dialect_insert(MetricHourly).values(rows)
    ex = stmt.excluded

    def _max(col, new):
        return greatest(func.coalesce(col, new), func.coalesce(new, col))

    stmt = stmt.on_conflict_do_update(
        index_elements=[MetricHourly.server_id, MetricHourly.hour],
        set_={
            "samples": MetricHourly.samples + ex.samples,
            "available_samples": MetricHourly.available_samples + ex.available_samples,
            "data_samples": MetricHourly.data_samples + ex.data_samples,
            "cpu_sum": MetricHourly.cpu_sum + ex.cpu_sum,
            "memory_sum": MetricHourly.memory_sum + ex.memory_sum,
            "latency_sum": MetricHourly.latency_sum + ex.latency_sum,
            "cpu_max": _max(MetricHourly.cpu_max, ex.cpu_max),
            "memory_max": _max(MetricHourly.memory_max, ex.memory_max),
            "disk_max": _max(MetricHourly.disk_max, ex.disk_max),
        },
    )
    await session.execute(stmt)


def rollup_row(server_id: int, at: datetime, probe: Probe) -> dict:
    has_data = probe.cpu_percent is not None
    return {
        "server_id": server_id,
        "hour": hour_floor(at),
        "samples": 1,
        "available_samples": 1 if probe.available else 0,
        "data_samples": 1 if has_data else 0,
        "cpu_sum": probe.cpu_percent or 0.0,
        "memory_sum": probe.memory_percent or 0.0,
        "latency_sum": probe.latency_ms or 0.0,
        "cpu_max": probe.cpu_percent,
        "memory_max": probe.memory_percent,
        "disk_max": probe.disk_percent,
    }


def sample_row(server_id: int, at: datetime, probe: Probe) -> dict:
    return {"server_id": server_id, "recorded_at": at, **probe.as_dict()}


class MonitoringEngine:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession], settings: Settings) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.history: dict[int, deque[tuple[datetime, Probe]]] = defaultdict(lambda: deque(maxlen=HISTORY_LEN))
        # Serialises state mutation between the monitoring cycle and recovery verification.
        self.state_lock = asyncio.Lock()
        self._last_retention: float = 0.0
        self._latest: dict[int, Probe] = {}

    # ------------------------------------------------------------------ history

    async def prime_history(self) -> None:
        window = timedelta(seconds=self.settings.monitor_interval_seconds * HISTORY_LEN * 2)
        async with self.session_factory() as session:
            since = datetime.now(UTC) - window
            rows = (await session.execute(
                select(MetricSample).where(MetricSample.recorded_at >= since)
                .order_by(MetricSample.recorded_at.asc())
            )).scalars()
            for row in rows:
                self.history[row.server_id].append((row.recorded_at, Probe(
                    row.heartbeat, row.health_check_ok, row.service_up, row.cpu_percent, row.memory_percent,
                    row.disk_percent, row.latency_ms, row.packet_loss_percent,
                )))

    def record_probe(self, server_id: int, at: datetime, probe: Probe) -> None:
        self.history[server_id].append((at, probe))

    def breach_run_start(self, server_id: int, rule: RuleSpec) -> datetime:
        """Timestamp of the first sample in the current consecutive breach run."""
        start = None
        for at, probe in reversed(self.history[server_id]):
            if not breaches(rule, probe):
                break
            start = at
        return start or datetime.now(UTC)

    # ------------------------------------------------------------------ cycle

    async def run_cycle(self, now: datetime | None = None) -> CycleReport:
        async with self.state_lock:
            started = time.perf_counter()
            now = now or datetime.now(UTC)
            report = CycleReport(at=now)
            async with self.session_factory() as session:
                if await settings_service.get_value(session, "monitoring.paused"):
                    report.skipped = "paused"
                    await self._heartbeat(session, report, now)
                    await session.commit()
                    return report
                await self._cycle(session, now, report)
                report.duration_ms = round((time.perf_counter() - started) * 1000, 2)
                await self._heartbeat(session, report, now)
                await session.commit()
                await self._refresh_gauges(session)
            prom.monitoring_cycle_seconds.observe(time.perf_counter() - started)
            return report

    async def _cycle(self, session: AsyncSession, now: datetime, report: CycleReport) -> None:
        servers = list((await session.execute(select(Server).order_by(Server.id))).scalars())
        report.servers = len(servers)
        faults = {
            f.server_id: f for f in (await session.execute(
                select(FaultInjection).where(FaultInjection.status == FaultStatus.active.value)
            )).scalars()
        }
        rules = [rule_spec(r) for r in (await session.execute(
            select(AlertRule).where(AlertRule.enabled.is_(True)).order_by(AlertRule.id)
        )).scalars()]
        rule_categories = {r.id: r.category for r in rules}
        firing: dict[tuple[int, int], Alert] = {
            (a.rule_id, a.server_id): a for a in (await session.execute(
                select(Alert).where(Alert.status == AlertStatus.firing.value)
            )).scalars()
        }
        open_incidents: dict[int, Incident] = {
            i.server_id: i for i in (await session.execute(
                select(Incident).where(Incident.status.in_([s.value for s in OPEN_INCIDENT_STATUSES]))
            )).scalars()
        }

        tick = tick_for(now, self.settings.monitor_interval_seconds)
        sample_rows, rollups = [], []
        latest: dict[int, Probe] = {}
        for server in servers:
            fault = faults.get(server.id)
            probe = generate(server.seed, tick, ActiveFault(fault.scenario, fault.severity) if fault else None)
            previous = self.history[server.id][-1][1] if self.history[server.id] else None
            self.record_probe(server.id, now, probe)
            latest[server.id] = probe
            sample_rows.append(sample_row(server.id, now, probe))
            rollups.append(rollup_row(server.id, now, probe))
            if probe.heartbeat:
                server.last_heartbeat_at = now
                if previous is not None and not previous.heartbeat:
                    server.booted_at = now  # came back from a crash: uptime restarts
            if probe.health_check_ok:
                server.last_health_check_at = now

        self._latest = latest
        await session.execute(insert(MetricSample), sample_rows)
        await upsert_hourly(session, rollups)
        prom.monitoring_samples_total.inc(len(sample_rows))

        # --- DETECT: rule evaluation with dedup ---------------------------------
        new_alerts_by_server: dict[int, list[Alert]] = defaultdict(list)
        firing_by_server: dict[int, list[Alert]] = defaultdict(list)
        for server in servers:
            probe = latest[server.id]
            history = [p for _, p in self.history[server.id]]
            for rule in rules:
                key = (rule.id, server.id)
                existing = firing.get(key)
                value = metric_value(probe, rule.metric)
                if existing is not None:
                    if breaches(rule, probe):
                        existing.last_seen_at = now
                        existing.occurrences += 1
                        existing.current_value = value
                        firing_by_server[server.id].append(existing)
                    else:
                        existing.status = AlertStatus.resolved.value
                        existing.resolved_at = now
                        report.alerts_resolved += 1
                elif is_firing(rule, history):
                    alert = Alert(
                        rule_id=rule.id, server_id=server.id, fingerprint=f"{rule.key}:{server.id}",
                        severity=rule.severity, status=AlertStatus.firing.value,
                        message=describe(rule, probe, server.hostname), current_value=value,
                        started_at=self.breach_run_start(server.id, rule), last_seen_at=now,
                    )
                    session.add(alert)
                    new_alerts_by_server[server.id].append(alert)
                    firing_by_server[server.id].append(alert)
                    report.alerts_opened += 1
                    prom.alerts_fired_total.labels(rule=rule.key, severity=rule.severity).inc()
        await session.flush()

        # --- server status -------------------------------------------------------
        for server in servers:
            status = derive_server_status(
                [(a.severity, rule_categories.get(a.rule_id, "")) for a in firing_by_server[server.id]]
            )
            if server.status != status:
                server.status = status

        # --- incidents: open / group / clear --------------------------------------
        min_severity = await settings_service.get_value(session, "incidents.min_severity")
        min_rank = SEVERITY_RANK[min_severity]
        auto_enabled = bool(await settings_service.get_value(session, "recovery.auto_execute_enabled"))
        server_by_id = {s.id: s for s in servers}

        for server_id, alerts in firing_by_server.items():
            qualifying = [a for a in alerts if SEVERITY_RANK[a.severity] >= min_rank]
            incident = open_incidents.get(server_id)
            if incident is None:
                if not qualifying:
                    continue
                incident = await incidents.open_incident(
                    session, server=server_by_id[server_id], alerts=qualifying,
                    rule_categories=rule_categories, fault=faults.get(server_id), now=now,
                )
                open_incidents[server_id] = incident
                report.incidents_opened.append(incident.id)
                audit.record(session, action="incident.opened", entity_type="incident", entity_id=incident.id,
                             summary=f"{incident.reference} opened: {incident.title}",
                             detail={"severity": incident.severity, "category": incident.category})
                if auto_enabled and await self._enqueue_auto_recovery(session, incident, now):
                    report.auto_recoveries += 1
                continue

            # A new simulated fault on a server that already has an open incident is
            # grouped into that incident; link it so the fault shows where it landed.
            fault = faults.get(server_id)
            if fault is not None and incident.fault_injection_id != fault.id:
                incident.fault_injection_id = fault.id
                incidents.add_event(session, incident, "fault_linked",
                                    f"Simulated {fault.scenario.replace('_', ' ')} fault grouped into this incident",
                                    data={"fault_id": fault.id}, at=now)

            # Group new alerts into the open incident.
            for alert in new_alerts_by_server.get(server_id, []):
                alert.incident_id = incident.id
                incidents.add_event(session, incident, "alert_linked", f"Alert linked: {alert.message}",
                                    data={"alert_id": alert.id, "severity": alert.severity}, at=now)
                if SEVERITY_RANK[alert.severity] > SEVERITY_RANK[incident.severity]:
                    incidents.add_event(session, incident, "severity_changed",
                                        f"Severity raised from {incident.severity} to {alert.severity}",
                                        data={"from": incident.severity, "to": alert.severity}, at=now)
                    incident.severity = alert.severity
            if incident.conditions_cleared_at is not None:
                incident.conditions_cleared_at = None
                incidents.add_event(session, incident, "conditions_returned",
                                    "Triggering conditions are breaching again", at=now)

        for server_id, incident in open_incidents.items():
            if not firing_by_server.get(server_id) and incident.conditions_cleared_at is None:
                incident.conditions_cleared_at = now
                incidents.add_event(
                    session, incident, "conditions_cleared",
                    "All linked alerts stopped firing. Incident stays open until resolved or verified by recovery.",
                    at=now,
                )

        await self._maybe_retention(session, now)

    async def _enqueue_auto_recovery(self, session: AsyncSession, incident: Incident, now: datetime) -> bool:
        runbooks = (await session.execute(
            select(Runbook).where(Runbook.enabled.is_(True), Runbook.auto_execute.is_(True)).order_by(Runbook.id)
        )).scalars()
        runbook = next((r for r in runbooks if incident.category in r.categories), None)
        if runbook is None:
            return False
        session.add(RecoveryExecution(
            incident_id=incident.id, runbook_id=runbook.id, server_id=incident.server_id,
            status=ExecutionStatus.pending.value, attempt=1, trigger=ExecutionTrigger.automatic.value,
            queued_at=now,
        ))
        incidents.transition(session, incident, IncidentStatus.recovery_in_progress, actor=None,
                             note=f"auto-recovery queued: {runbook.name}", now=now)
        return True

    async def _maybe_retention(self, session: AsyncSession, now: datetime) -> None:
        if time.monotonic() - self._last_retention < 600:
            return
        self._last_retention = time.monotonic()
        raw_cutoff = now - timedelta(days=self.settings.raw_retention_days)
        hourly_cutoff = now - timedelta(days=self.settings.hourly_retention_days)
        audit_cutoff = now - timedelta(days=self.settings.audit_retention_days)
        r1 = await session.execute(delete(MetricSample).where(MetricSample.recorded_at < raw_cutoff))
        r2 = await session.execute(delete(MetricHourly).where(MetricHourly.hour < hourly_cutoff))
        r3 = await session.execute(delete(AuditEvent).where(AuditEvent.created_at < audit_cutoff))
        if r1.rowcount or r2.rowcount or r3.rowcount:
            logger.info("Retention removed %s raw samples, %s rollups, %s audit events",
                        r1.rowcount, r2.rowcount, r3.rowcount)

    async def _heartbeat(self, session: AsyncSession, report: CycleReport, now: datetime) -> None:
        # Liveness uses wall-clock time, not the (possibly back-dated) cycle timestamp.
        await settings_service.write_internal(session, settings_service.WORKER_HEARTBEAT_KEY, {
            "at": datetime.now(UTC).isoformat(), "cycle_at": now.isoformat(),
            "servers": report.servers, "cycle_ms": report.duration_ms,
            "paused": report.skipped == "paused",
        })

    async def _refresh_gauges(self, session: AsyncSession) -> None:
        for status in ServerStatus:
            prom.servers_by_status.labels(status=status.value).set(0)
        rows = await session.execute(select(Server.status, func.count()).group_by(Server.status))
        total = available = 0
        for status, count in rows:
            prom.servers_by_status.labels(status=status).set(count)
            total += count
            if status != ServerStatus.unavailable.value:
                available += count
        prom.fleet_availability.set(available / total if total else 0)

        branch_rank = {"healthy": 0, "degraded": 1, "unavailable": 2}
        worst: dict[int, int] = {}
        for branch_id, status in await session.execute(select(Server.branch_id, Server.status)):
            worst[branch_id] = max(worst.get(branch_id, 0), branch_rank[status])
        names = {v: k for k, v in branch_rank.items()}
        counts = {k: 0 for k in branch_rank}
        for rank in worst.values():
            counts[names[rank]] += 1
        for status, count in counts.items():
            prom.branches_by_status.labels(status=status).set(count)

        for severity in Severity:
            prom.alerts_firing.labels(severity=severity.value).set(0)
            prom.incidents_open.labels(severity=severity.value).set(0)
        for severity, count in await session.execute(
            select(Alert.severity, func.count()).where(Alert.status == AlertStatus.firing.value)
            .group_by(Alert.severity)
        ):
            prom.alerts_firing.labels(severity=severity).set(count)
        for severity, count in await session.execute(
            select(Incident.severity, func.count())
            .where(Incident.status.in_([s.value for s in OPEN_INCIDENT_STATUSES])).group_by(Incident.severity)
        ):
            prom.incidents_open.labels(severity=severity).set(count)

        probes = [p for p in self._latest.values() if p.cpu_percent is not None]
        for name, attr in (("cpu", "cpu_percent"), ("memory", "memory_percent"), ("disk", "disk_percent")):
            values = [getattr(p, attr) for p in probes]
            prom.fleet_resource_avg.labels(resource=name).set(sum(values) / len(values) if values else 0)


# Re-exported for typing convenience in tests.
__all__ = ["Branch", "CycleReport", "IncidentEvent", "MonitoringEngine", "derive_server_status"]
