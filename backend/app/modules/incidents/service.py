"""Incident lifecycle: creation, state machine, timeline, notes and assignment."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import Select, case, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, InvalidTransitionError, NotFoundError
from app.models import Alert, Branch, FaultInjection, Incident, IncidentEvent, Server, User
from app.models.enums import (
    CATEGORY_PRECEDENCE,
    OPEN_INCIDENT_STATUSES,
    SEVERITY_RANK,
    IncidentCategory,
    IncidentStatus,
)
from app.observability import metrics as prom

S = IncidentStatus

# Allowed manual + automatic transitions.
TRANSITIONS: dict[S, set[S]] = {
    S.detected: {S.acknowledged, S.investigating, S.recovery_in_progress, S.resolved},
    S.acknowledged: {S.investigating, S.recovery_in_progress, S.resolved},
    S.investigating: {S.recovery_in_progress, S.resolved},
    S.recovery_in_progress: {S.investigating, S.resolved},
    S.resolved: {S.closed, S.investigating},
    S.closed: set(),
}

CATEGORY_TITLES = {
    IncidentCategory.server_crash: "Server unreachable — heartbeat lost",
    IncidentCategory.network_connectivity: "Network connectivity degraded",
    IncidentCategory.service_unavailable: "Primary service unavailable",
    IncidentCategory.health_check_timeout: "Health checks timing out",
    IncidentCategory.disk_space: "Disk space critical",
    IncidentCategory.memory_exhaustion: "Memory exhaustion",
    IncidentCategory.cpu_saturation: "CPU saturation",
}

SEVERITY_ORDER = case(
    {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}, value=Incident.severity, else_=0
)


def add_event(
    session: AsyncSession, incident: Incident, kind: str, message: str,
    *, actor: User | None = None, data: dict | None = None, at: datetime | None = None,
) -> IncidentEvent:
    event = IncidentEvent(
        incident_id=incident.id, kind=kind, message=message, actor_id=actor.id if actor else None,
        data=data or {}, created_at=at or datetime.now(UTC),
    )
    session.add(event)
    return event


def pick_category(alerts: Sequence[Alert], rule_categories: dict[int, str]) -> tuple[str, str]:
    """Severity = worst alert; category = most fundamental among the worst alerts."""
    top = max(SEVERITY_RANK[a.severity] for a in alerts)
    worst = [a for a in alerts if SEVERITY_RANK[a.severity] == top]
    categories = {rule_categories[a.rule_id] for a in worst}
    category = min(categories, key=CATEGORY_PRECEDENCE.index)
    return worst[0].severity, category


async def open_incident(
    session: AsyncSession, *, server: Server, alerts: Sequence[Alert], rule_categories: dict[int, str],
    fault: FaultInjection | None, now: datetime,
) -> Incident:
    severity, category = pick_category(alerts, rule_categories)
    onset = min(a.started_at for a in alerts)
    if fault is not None and fault.started_at < onset:
        onset = fault.started_at
    snapshot = {
        "alerts": [
            {"rule_id": a.rule_id, "severity": a.severity, "message": a.message, "value": a.current_value}
            for a in alerts
        ],
    }
    incident = Incident(
        server_id=server.id,
        fault_injection_id=fault.id if fault else None,
        category=category,
        severity=severity,
        status=S.detected.value,
        title=f"{CATEGORY_TITLES[IncidentCategory(category)]} on {server.hostname}",
        description="; ".join(a.message for a in alerts),
        trigger_snapshot=snapshot,
        onset_at=onset,
        detected_at=now,
    )
    session.add(incident)
    await session.flush()
    for alert in alerts:
        alert.incident_id = incident.id
    detect_seconds = max(0.0, (now - onset).total_seconds())
    add_event(
        session, incident, "detected",
        f"Detected by monitoring: {len(alerts)} alert(s) firing. Time to detect {detect_seconds:.0f}s.",
        data={"alert_ids": [a.id for a in alerts], "detection_seconds": detect_seconds}, at=now,
    )
    prom.incidents_opened_total.labels(category=category, severity=severity).inc()
    prom.detection_latency_seconds.observe(detect_seconds)
    return incident


def _ensure_transition(incident: Incident, target: S) -> None:
    current = S(incident.status)
    if target not in TRANSITIONS[current]:
        raise InvalidTransitionError(
            f"Cannot move incident from '{current.value}' to '{target.value}'",
            details={"allowed": sorted(s.value for s in TRANSITIONS[current])},
        )


def transition(
    session: AsyncSession, incident: Incident, target: S, *, actor: User | None, note: str | None = None,
    now: datetime | None = None,
) -> None:
    _ensure_transition(incident, target)
    now = now or datetime.now(UTC)
    previous = incident.status
    incident.status = target.value
    if target is S.acknowledged and incident.acknowledged_at is None:
        incident.acknowledged_at = now
    if target is S.resolved:
        incident.resolved_at = now
    if target is S.closed:
        incident.closed_at = now
    if target is S.investigating and previous == S.resolved.value:
        incident.resolved_at = None
        incident.resolved_by_recovery = False
    message = f"Status changed from {previous.replace('_', ' ')} to {target.value.replace('_', ' ')}"
    if note:
        message += f" — {note}"
    add_event(session, incident, "status_changed", message, actor=actor,
              data={"from": previous, "to": target.value}, at=now)


def acknowledge(session: AsyncSession, incident: Incident, actor: User) -> None:
    if incident.status != S.detected.value:
        raise InvalidTransitionError("Only newly detected incidents can be acknowledged")
    transition(session, incident, S.acknowledged, actor=actor)
    if incident.assignee_id is None:
        incident.assignee_id = actor.id
        add_event(session, incident, "assigned", f"Assigned to {actor.full_name}", actor=actor,
                  data={"assignee_id": actor.id})


def assign(session: AsyncSession, incident: Incident, assignee: User | None, actor: User) -> None:
    _require_open(incident)
    incident.assignee_id = assignee.id if assignee else None
    message = f"Assigned to {assignee.full_name}" if assignee else "Unassigned"
    add_event(session, incident, "assigned", message, actor=actor,
              data={"assignee_id": assignee.id if assignee else None})


def add_note(session: AsyncSession, incident: Incident, body: str, actor: User) -> IncidentEvent:
    if incident.status == S.closed.value:
        raise InvalidTransitionError("Closed incidents are read-only")
    return add_event(session, incident, "note", body, actor=actor)


def resolve_manually(session: AsyncSession, incident: Incident, summary: str, actor: User) -> None:
    if incident.status == S.recovery_in_progress.value:
        raise InvalidTransitionError("Wait for the running recovery to finish before resolving manually")
    transition(session, incident, S.resolved, actor=actor, note="resolved manually")
    incident.resolution_summary = summary
    incident.resolved_by_recovery = False
    prom.incidents_resolved_total.labels(category=incident.category, via="manual").inc()


def _require_open(incident: Incident) -> None:
    if incident.status not in {s.value for s in OPEN_INCIDENT_STATUSES}:
        raise InvalidTransitionError("Incident is not open")


async def get_or_404(session: AsyncSession, incident_id: int) -> Incident:
    incident = await session.get(Incident, incident_id)
    if incident is None:
        raise NotFoundError("Incident not found")
    return incident


def parse_reference(value: str) -> int | None:
    value = value.strip().upper()
    if value.startswith("INC-") and value[4:].isdigit():
        return int(value[4:])
    return None


def list_query(
    *, status: list[str] | None = None, severity: list[str] | None = None, category: str | None = None,
    branch_id: int | None = None, server_id: int | None = None, assignee_id: int | None = None,
    q: str | None = None, open_only: bool = False, sort: str = "-detected_at",
) -> Select:
    stmt = (
        select(Incident, Server.hostname, Branch.id, Branch.code, Branch.name)
        .join(Server, Server.id == Incident.server_id)
        .join(Branch, Branch.id == Server.branch_id)
    )
    if open_only:
        stmt = stmt.where(Incident.status.in_([s.value for s in OPEN_INCIDENT_STATUSES]))
    if status:
        stmt = stmt.where(Incident.status.in_(status))
    if severity:
        stmt = stmt.where(Incident.severity.in_(severity))
    if category:
        stmt = stmt.where(Incident.category == category)
    if branch_id:
        stmt = stmt.where(Branch.id == branch_id)
    if server_id:
        stmt = stmt.where(Incident.server_id == server_id)
    if assignee_id:
        stmt = stmt.where(Incident.assignee_id == assignee_id)
    if q:
        ref = parse_reference(q)
        like = f"%{q.lower()}%"
        conditions = [Incident.title.ilike(like), Server.hostname.ilike(like), Branch.name.ilike(like)]
        if ref is not None:
            conditions.append(Incident.id == ref)
        stmt = stmt.where(or_(*conditions))

    sort_columns = {
        "detected_at": Incident.detected_at,
        "severity": SEVERITY_ORDER,
        "status": Incident.status,
        "updated_at": Incident.updated_at,
    }
    descending = sort.startswith("-")
    column = sort_columns.get(sort.lstrip("-"))
    if column is None:
        raise AppError(f"Unsupported sort '{sort}'", code="validation_error")
    primary = column.desc() if descending else column.asc()
    return stmt.order_by(primary, Incident.id.desc())
