from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, select

from app.core.errors import NotFoundError
from app.core.pagination import Page, PageParams, paginate
from app.core.security import Permission, Role
from app.models import RecoveryExecution, Runbook, User
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, require_permission
from app.modules.recovery import service
from app.modules.recovery.adapters import ACTIONS

router = APIRouter(tags=["recovery"])


class RunbookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    name: str
    description: str
    categories: list[str]
    steps: list[dict]
    max_attempts: int
    step_timeout_seconds: float
    min_role: Role
    auto_execute: bool
    enabled: bool
    updated_at: datetime
    executions_30d: int = 0
    success_rate_30d: float | None = None


class RunbookUpdate(BaseModel):
    enabled: bool | None = None
    auto_execute: bool | None = None
    max_attempts: int | None = Field(default=None, ge=1, le=10)
    step_timeout_seconds: float | None = Field(default=None, ge=1, le=600)
    min_role: Role | None = None


class ExecutionRead(BaseModel):
    id: int
    incident_id: int
    incident_reference: str
    incident_title: str
    runbook_id: int
    runbook_name: str
    server_id: int
    hostname: str
    status: str
    attempt: int
    trigger: str
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    duration_seconds: float | None
    step_results: list[dict]
    verification: dict
    error: str | None


def _execution(row) -> ExecutionRead:
    e, runbook_name, hostname, title = row
    duration = (e.finished_at - e.started_at).total_seconds() if e.finished_at and e.started_at else None
    return ExecutionRead(
        id=e.id, incident_id=e.incident_id, incident_reference=f"INC-{e.incident_id:05d}", incident_title=title,
        runbook_id=e.runbook_id, runbook_name=runbook_name, server_id=e.server_id, hostname=hostname,
        status=e.status, attempt=e.attempt, trigger=e.trigger, queued_at=e.queued_at, started_at=e.started_at,
        finished_at=e.finished_at, duration_seconds=duration, step_results=e.step_results,
        verification=e.verification, error=e.error,
    )


@router.get("/runbooks", response_model=list[RunbookRead])
async def list_runbooks(_: CurrentUser, db: DbSession):
    since = datetime.now(UTC) - timedelta(days=30)
    stats = {
        rid: (total, ok) for rid, total, ok in await db.execute(
            select(RecoveryExecution.runbook_id, func.count(),
                   func.sum(case((RecoveryExecution.status == "succeeded", 1), else_=0)))
            .where(RecoveryExecution.finished_at >= since,
                   RecoveryExecution.status.in_(["succeeded", "failed", "timed_out"]))
            .group_by(RecoveryExecution.runbook_id)
        )
    }
    out = []
    for rb in (await db.execute(select(Runbook).order_by(Runbook.id))).scalars():
        item = RunbookRead.model_validate(rb)
        total, ok = stats.get(rb.id, (0, 0))
        item.executions_30d = total
        item.success_rate_30d = round(ok / total, 4) if total else None
        out.append(item)
    return out


@router.patch("/runbooks/{runbook_id}", response_model=RunbookRead)
async def update_runbook(
    runbook_id: int, body: RunbookUpdate, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.runbooks_manage)),
):
    runbook = await db.get(Runbook, runbook_id)
    if runbook is None:
        raise NotFoundError("Runbook not found")
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(runbook, key, value.value if hasattr(value, "value") else value)
    audit.record(db, action="runbook.updated", entity_type="runbook", entity_id=runbook.id,
                 summary=f"Updated runbook '{runbook.name}'", actor=actor,
                 detail={"changes": {k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()}},
                 request=request)
    await db.commit()
    await db.refresh(runbook)
    return RunbookRead.model_validate(runbook)


@router.get("/recovery/actions")
async def list_actions(_: CurrentUser) -> list[dict]:
    return [{"key": a.key, "label": a.label, "kind": a.kind, "addresses": sorted(a.clears)} for a in ACTIONS.values()]


@router.get("/recovery/executions", response_model=Page[ExecutionRead])
async def list_executions(
    _: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
    status: Literal["pending", "running", "succeeded", "failed", "timed_out", "cancelled"] | None = None,
    incident_id: int | None = None,
):
    rows, meta = await paginate(db, service.list_query(status=status, incident_id=incident_id), params)
    return Page(items=[_execution(r) for r in rows], meta=meta)


@router.get("/recovery/executions/{execution_id}", response_model=ExecutionRead)
async def get_execution(execution_id: int, _: CurrentUser, db: DbSession):
    row = (await db.execute(service.list_query().where(RecoveryExecution.id == execution_id))).first()
    if row is None:
        raise NotFoundError("Execution not found")
    return _execution(row)


@router.post("/recovery/executions/{execution_id}/cancel", response_model=ExecutionRead)
async def cancel_execution(
    execution_id: int, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.recovery_execute)),
):
    execution = await db.get(RecoveryExecution, execution_id)
    if execution is None:
        raise NotFoundError("Execution not found")
    await service.cancel(db, execution, actor, request)
    await db.commit()
    row = (await db.execute(service.list_query().where(RecoveryExecution.id == execution_id))).one()
    return _execution(row)
