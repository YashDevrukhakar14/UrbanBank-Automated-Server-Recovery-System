from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from app.core.errors import InvalidTransitionError, NotFoundError
from app.core.pagination import Page, PageParams, paginate
from app.core.security import Permission, role_at_least
from app.models import (
    Alert,
    AlertRule,
    Branch,
    FaultInjection,
    Incident,
    IncidentEvent,
    RecoveryExecution,
    Runbook,
    Server,
    User,
)
from app.models.enums import IncidentStatus, Severity
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, require_permission
from app.modules.auth.schemas import UserBrief
from app.modules.incidents import service
from app.modules.incidents.schemas import (
    AssignRequest,
    ExecutionBrief,
    IncidentDetail,
    IncidentListItem,
    LinkedAlert,
    NoteRequest,
    RecoveryRequest,
    ResolveRequest,
    RunbookOption,
    TimelineEvent,
    TransitionRequest,
)
from app.modules.recovery import service as recovery

router = APIRouter(prefix="/incidents", tags=["incidents"])
Manager = Annotated[User, Depends(require_permission(Permission.incidents_manage))]


@router.get("", response_model=Page[IncidentListItem])
async def list_incidents(
    user: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
    status: Annotated[list[IncidentStatus] | None, Query()] = None,
    severity: Annotated[list[Severity] | None, Query()] = None,
    category: Annotated[str | None, Query(max_length=40)] = None,
    branch_id: int | None = None, server_id: int | None = None,
    assignee: Literal["me", "unassigned"] | None = None,
    open_only: bool = False,
    q: Annotated[str | None, Query(max_length=80)] = None,
    sort: Literal["-detected_at", "detected_at", "-severity", "severity", "status", "-updated_at"] = "-detected_at",
):
    stmt = service.list_query(
        status=[s.value for s in status] if status else None,
        severity=[s.value for s in severity] if severity else None,
        category=category, branch_id=branch_id, server_id=server_id,
        assignee_id=user.id if assignee == "me" else None, q=q, open_only=open_only, sort=sort,
    )
    if assignee == "unassigned":
        stmt = stmt.where(Incident.assignee_id.is_(None))
    rows, meta = await paginate(db, stmt, params)
    now = datetime.now(UTC)
    items = [
        IncidentListItem(
            id=i.id, reference=i.reference, title=i.title, category=i.category, severity=i.severity,
            status=i.status, server_id=i.server_id, hostname=host, branch_id=bid, branch_code=code,
            branch_name=bname, detected_at=i.detected_at, resolved_at=i.resolved_at, assignee_id=i.assignee_id,
            escalated=i.escalated, origin=i.origin,
            age_seconds=((i.resolved_at or now) - i.detected_at).total_seconds(),
        )
        for i, host, bid, code, bname in rows
    ]
    return Page(items=items, meta=meta)


async def _detail(db, incident: Incident, user: User) -> IncidentDetail:
    server = await db.get(Server, incident.server_id)
    branch = await db.get(Branch, server.branch_id)
    assignee = await db.get(User, incident.assignee_id) if incident.assignee_id else None
    fault = await db.get(FaultInjection, incident.fault_injection_id) if incident.fault_injection_id else None
    alert_rows = (await db.execute(
        select(Alert, AlertRule.name).join(AlertRule, AlertRule.id == Alert.rule_id)
        .where(Alert.incident_id == incident.id).order_by(Alert.started_at)
    )).all()
    exec_rows = (await db.execute(
        select(RecoveryExecution, Runbook.name).join(Runbook, Runbook.id == RecoveryExecution.runbook_id)
        .where(RecoveryExecution.incident_id == incident.id).order_by(RecoveryExecution.id.desc())
    )).all()
    runbooks = await recovery.applicable_runbooks(db, incident)
    allowed = sorted(s.value for s in service.TRANSITIONS[IncidentStatus(incident.status)])
    resolve_seconds = (incident.resolved_at - incident.detected_at).total_seconds() if incident.resolved_at else None
    return IncidentDetail(
        id=incident.id, reference=incident.reference, title=incident.title, description=incident.description,
        category=incident.category, severity=incident.severity, status=incident.status, origin=incident.origin,
        server={"id": server.id, "hostname": server.hostname, "role": server.role, "ip_address": server.ip_address,
                "status": server.status, "agent_type": server.agent_type},
        branch={"id": branch.id, "code": branch.code, "name": branch.name, "city": branch.city},
        onset_at=incident.onset_at, detected_at=incident.detected_at, acknowledged_at=incident.acknowledged_at,
        resolved_at=incident.resolved_at, closed_at=incident.closed_at,
        conditions_cleared_at=incident.conditions_cleared_at,
        time_to_detect_seconds=(incident.detected_at - incident.onset_at).total_seconds(),
        time_to_resolve_seconds=resolve_seconds,
        assignee=UserBrief.model_validate(assignee) if assignee else None,
        escalated=incident.escalated, resolved_by_recovery=incident.resolved_by_recovery,
        resolution_summary=incident.resolution_summary, trigger_snapshot=incident.trigger_snapshot,
        fault={"id": fault.id, "scenario": fault.scenario, "severity": fault.severity,
               "recovery_behavior": fault.recovery_behavior, "status": fault.status,
               "started_at": fault.started_at, "cleared_at": fault.cleared_at} if fault else None,
        alerts=[LinkedAlert(id=a.id, rule_name=name, severity=a.severity, status=a.status, message=a.message,
                            current_value=a.current_value, started_at=a.started_at, resolved_at=a.resolved_at)
                for a, name in alert_rows],
        executions=[ExecutionBrief(id=e.id, runbook_id=e.runbook_id, runbook_name=name, status=e.status,
                                   attempt=e.attempt, trigger=e.trigger, queued_at=e.queued_at,
                                   started_at=e.started_at, finished_at=e.finished_at, step_results=e.step_results,
                                   verification=e.verification, error=e.error) for e, name in exec_rows],
        runbooks=[RunbookOption(id=r.id, key=r.key, name=r.name, description=r.description, steps=r.steps,
                                max_attempts=r.max_attempts, min_role=r.min_role,
                                allowed=role_at_least(user.role, r.min_role)) for r in runbooks],
        allowed_transitions=allowed,
    )


async def _load(db, incident_ref: str) -> Incident:
    incident_id = int(incident_ref) if incident_ref.isdigit() else service.parse_reference(incident_ref)
    if incident_id is None:
        raise NotFoundError("Incident not found")
    return await service.get_or_404(db, incident_id)


@router.get("/{incident_ref}", response_model=IncidentDetail)
async def get_incident(incident_ref: str, user: CurrentUser, db: DbSession):
    return await _detail(db, await _load(db, incident_ref), user)


@router.get("/{incident_ref}/timeline", response_model=list[TimelineEvent])
async def timeline(incident_ref: str, _: CurrentUser, db: DbSession):
    incident = await _load(db, incident_ref)
    rows = (await db.execute(
        select(IncidentEvent, User).outerjoin(User, User.id == IncidentEvent.actor_id)
        .where(IncidentEvent.incident_id == incident.id)
        .order_by(IncidentEvent.created_at.asc(), IncidentEvent.id.asc())
    )).all()
    return [TimelineEvent(id=e.id, kind=e.kind, message=e.message,
                          actor=UserBrief.model_validate(u) if u else None, data=e.data, created_at=e.created_at)
            for e, u in rows]


async def _commit_and_detail(db, incident: Incident, actor: User) -> IncidentDetail:
    await db.commit()
    await db.refresh(incident)
    return await _detail(db, incident, actor)


@router.post("/{incident_ref}/acknowledge", response_model=IncidentDetail)
async def acknowledge(incident_ref: str, request: Request, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    service.acknowledge(db, incident, actor)
    audit.record(db, action="incident.acknowledged", entity_type="incident", entity_id=incident.id,
                 summary=f"{incident.reference} acknowledged", actor=actor, request=request)
    return await _commit_and_detail(db, incident, actor)


@router.post("/{incident_ref}/transition", response_model=IncidentDetail)
async def transition(incident_ref: str, body: TransitionRequest, request: Request, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    if body.status in (IncidentStatus.resolved, IncidentStatus.recovery_in_progress):
        raise InvalidTransitionError("Use the resolve or recovery endpoints for this transition")
    if body.status is IncidentStatus.acknowledged:
        service.acknowledge(db, incident, actor)
    else:
        service.transition(db, incident, body.status, actor=actor, note=body.note)
    audit.record(db, action="incident.status_changed", entity_type="incident", entity_id=incident.id,
                 summary=f"{incident.reference} moved to {body.status.value.replace('_', ' ')}", actor=actor,
                 request=request)
    return await _commit_and_detail(db, incident, actor)


@router.post("/{incident_ref}/assign", response_model=IncidentDetail)
async def assign(incident_ref: str, body: AssignRequest, request: Request, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    assignee = None
    if body.assignee_id is not None:
        assignee = await db.get(User, body.assignee_id)
        if assignee is None or not assignee.is_active:
            raise NotFoundError("Assignee not found")
    service.assign(db, incident, assignee, actor)
    audit.record(db, action="incident.assigned", entity_type="incident", entity_id=incident.id,
                 summary=f"{incident.reference} assigned to {assignee.email if assignee else 'nobody'}",
                 actor=actor, request=request)
    return await _commit_and_detail(db, incident, actor)


@router.post("/{incident_ref}/notes", response_model=TimelineEvent, status_code=201)
async def add_note(incident_ref: str, body: NoteRequest, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    event = service.add_note(db, incident, body.body.strip(), actor)
    await db.commit()
    return TimelineEvent(id=event.id, kind=event.kind, message=event.message,
                         actor=UserBrief.model_validate(actor), data=event.data, created_at=event.created_at)


@router.post("/{incident_ref}/resolve", response_model=IncidentDetail)
async def resolve(incident_ref: str, body: ResolveRequest, request: Request, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    service.resolve_manually(db, incident, body.summary.strip(), actor)
    audit.record(db, action="incident.resolved", entity_type="incident", entity_id=incident.id,
                 summary=f"{incident.reference} resolved manually", actor=actor, request=request)
    return await _commit_and_detail(db, incident, actor)


@router.post("/{incident_ref}/close", response_model=IncidentDetail)
async def close(incident_ref: str, request: Request, db: DbSession, actor: Manager):
    incident = await _load(db, incident_ref)
    service.transition(db, incident, IncidentStatus.closed, actor=actor)
    audit.record(db, action="incident.closed", entity_type="incident", entity_id=incident.id,
                 summary=f"{incident.reference} closed", actor=actor, request=request)
    return await _commit_and_detail(db, incident, actor)


@router.post("/{incident_ref}/recovery", response_model=ExecutionBrief, status_code=202)
async def request_recovery(
    incident_ref: str, body: RecoveryRequest, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.recovery_execute)),
):
    incident = await _load(db, incident_ref)
    execution = await recovery.request_recovery(db, incident=incident, runbook_id=body.runbook_id, actor=actor,
                                                request=request)
    await db.commit()
    runbook = await db.get(Runbook, execution.runbook_id)
    return ExecutionBrief(id=execution.id, runbook_id=runbook.id, runbook_name=runbook.name,
                          status=execution.status, attempt=execution.attempt, trigger=execution.trigger,
                          queued_at=execution.queued_at, started_at=None, finished_at=None, step_results=[],
                          verification={}, error=None)
