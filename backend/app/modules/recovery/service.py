"""Recovery requests from the API: validation, authorization and queueing."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, InvalidTransitionError, NotFoundError, PermissionDeniedError
from app.core.security import ROLE_LABELS, Role, role_at_least
from app.models import Incident, RecoveryExecution, Runbook, Server, User
from app.models.enums import OPEN_INCIDENT_STATUSES, ExecutionStatus, ExecutionTrigger, IncidentStatus
from app.modules.audit import service as audit
from app.modules.incidents import service as incidents
from app.modules.recovery.adapters import ACTIONS

ACTIVE_EXECUTION = (ExecutionStatus.pending.value, ExecutionStatus.running.value)


async def active_execution(session: AsyncSession, incident_id: int) -> RecoveryExecution | None:
    return (await session.execute(
        select(RecoveryExecution).where(RecoveryExecution.incident_id == incident_id,
                                        RecoveryExecution.status.in_(ACTIVE_EXECUTION))
    )).scalar_one_or_none()


async def applicable_runbooks(session: AsyncSession, incident: Incident) -> list[Runbook]:
    rows = (await session.execute(select(Runbook).where(Runbook.enabled.is_(True)).order_by(Runbook.id))).scalars()
    return [r for r in rows if incident.category in r.categories]


async def request_recovery(
    session: AsyncSession, *, incident: Incident, runbook_id: int, actor: User, request=None,
) -> RecoveryExecution:
    # 1. validate target
    if incident.status not in {s.value for s in OPEN_INCIDENT_STATUSES}:
        raise InvalidTransitionError("Recovery can only run against an open incident")
    server = await session.get(Server, incident.server_id)
    if server is None:
        raise NotFoundError("Target server no longer exists")
    runbook = await session.get(Runbook, runbook_id)
    if runbook is None or not runbook.enabled:
        raise NotFoundError("Runbook not found or disabled")
    if incident.category not in runbook.categories:
        raise AppError(f"Runbook '{runbook.name}' does not apply to {incident.category.replace('_', ' ')} incidents",
                       code="runbook_not_applicable")
    if server.agent_type != "simulated" and get_settings().recovery_adapter != "allowlisted_http":
        raise AppError("No recovery adapter is configured for real infrastructure", code="adapter_unavailable")
    # 2. permitted?
    if not role_at_least(actor.role, runbook.min_role):
        raise PermissionDeniedError(f"Runbook requires {ROLE_LABELS[Role(runbook.min_role)]} or higher")
    if await active_execution(session, incident.id):
        raise ConflictError("A recovery is already queued or running for this incident")

    # 3. record attempt
    now = datetime.now(UTC)
    execution = RecoveryExecution(
        incident_id=incident.id, runbook_id=runbook.id, server_id=server.id,
        status=ExecutionStatus.pending.value, attempt=1, trigger=ExecutionTrigger.manual.value,
        triggered_by_id=actor.id, queued_at=now,
    )
    session.add(execution)
    await session.flush()
    if incident.status != IncidentStatus.recovery_in_progress.value:
        incidents.transition(session, incident, IncidentStatus.recovery_in_progress, actor=actor, now=now)
    if incident.escalated:
        incident.escalated = False
    incidents.add_event(session, incident, "recovery_queued", f"Runbook '{runbook.name}' queued",
                        actor=actor, data={"execution_id": execution.id, "runbook_id": runbook.id}, at=now)
    audit.record(session, action="recovery.requested", entity_type="incident", entity_id=incident.id,
                 summary=f"Recovery '{runbook.name}' requested for {incident.reference}",
                 actor=actor, detail={"execution_id": execution.id}, request=request)
    return execution


async def cancel(session: AsyncSession, execution: RecoveryExecution, actor: User, request=None) -> None:
    if execution.status != ExecutionStatus.pending.value:
        raise ConflictError("Only queued executions can be cancelled")
    execution.status = ExecutionStatus.cancelled.value
    execution.finished_at = datetime.now(UTC)
    execution.error = f"Cancelled by {actor.email}"
    incident = await session.get(Incident, execution.incident_id)
    if incident and incident.status == IncidentStatus.recovery_in_progress.value:
        incidents.transition(session, incident, IncidentStatus.investigating, actor=actor,
                             note="queued recovery cancelled")
    audit.record(session, action="recovery.cancelled", entity_type="recovery_execution", entity_id=execution.id,
                 summary=f"Cancelled recovery execution #{execution.id}", actor=actor, request=request)


def list_query(*, status: str | None = None, incident_id: int | None = None) -> Select:
    stmt = (
        select(RecoveryExecution, Runbook.name, Server.hostname, Incident.title)
        .join(Runbook, Runbook.id == RecoveryExecution.runbook_id)
        .join(Server, Server.id == RecoveryExecution.server_id)
        .join(Incident, Incident.id == RecoveryExecution.incident_id)
        .order_by(RecoveryExecution.queued_at.desc(), RecoveryExecution.id.desc())
    )
    if status:
        stmt = stmt.where(RecoveryExecution.status == status)
    if incident_id:
        stmt = stmt.where(RecoveryExecution.incident_id == incident_id)
    return stmt


def validate_steps(steps: list[dict]) -> list[dict]:
    if not steps:
        raise AppError("A runbook needs at least one step", code="validation_error")
    unknown = [s.get("action") for s in steps if s.get("action") not in ACTIONS]
    if unknown:
        raise AppError(f"Unknown actions: {', '.join(map(str, unknown))}", code="validation_error")
    return [{"action": s["action"], "label": ACTIONS[s["action"]].label} for s in steps]
