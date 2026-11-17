from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.core.errors import NotFoundError
from app.core.pagination import Page, PageParams, paginate
from app.core.security import Permission
from app.models import FaultInjection, User
from app.models.enums import FaultScenario, FaultSeverity, RecoveryBehavior
from app.modules.auth.deps import CurrentUser, DbSession, require_permission
from app.modules.simulation import service

router = APIRouter(prefix="/simulation", tags=["simulation"])
Operator = Annotated[User, Depends(require_permission(Permission.simulation_run))]


class FaultCreate(BaseModel):
    server_id: int
    scenario: FaultScenario
    severity: FaultSeverity = FaultSeverity.high
    recovery_behavior: RecoveryBehavior = RecoveryBehavior.recoverable
    note: str | None = Field(default=None, max_length=500)


class FaultRead(BaseModel):
    id: int
    server_id: int
    hostname: str
    branch_code: str
    scenario: str
    severity: str
    recovery_behavior: str
    status: str
    note: str | None
    started_at: datetime
    cleared_at: datetime | None
    cleared_by: str | None
    incident_id: int | None
    incident_reference: str | None


def _fault(row) -> FaultRead:
    f, hostname, code, incident_id = row
    return FaultRead(
        id=f.id, server_id=f.server_id, hostname=hostname, branch_code=code, scenario=f.scenario,
        severity=f.severity, recovery_behavior=f.recovery_behavior, status=f.status, note=f.note,
        started_at=f.started_at, cleared_at=f.cleared_at, cleared_by=f.cleared_by, incident_id=incident_id,
        incident_reference=f"INC-{incident_id:05d}" if incident_id else None,
    )


@router.get("/scenarios")
async def scenarios(_: CurrentUser) -> list[dict]:
    return [
        {**s, "key": s["key"].value, "expected_category": s["expected_category"].value}
        for s in service.SCENARIOS
    ]


@router.get("/faults", response_model=Page[FaultRead])
async def list_faults(_: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
                      status: Literal["active", "cleared"] | None = None):
    rows, meta = await paginate(db, service.list_query(status=status), params)
    return Page(items=[_fault(r) for r in rows], meta=meta)


@router.get("/faults/{fault_id}", response_model=FaultRead)
async def get_fault(fault_id: int, _: CurrentUser, db: DbSession):
    row = (await db.execute(service.list_query().where(FaultInjection.id == fault_id))).first()
    if row is None:
        raise NotFoundError("Fault not found")
    return _fault(row)


@router.post("/faults", response_model=FaultRead, status_code=201)
async def inject(body: FaultCreate, request: Request, db: DbSession, actor: Operator):
    fault = await service.inject(
        db, server_id=body.server_id, scenario=body.scenario.value, severity=body.severity.value,
        recovery_behavior=body.recovery_behavior.value, note=body.note, actor=actor, request=request,
    )
    await db.commit()
    row = (await db.execute(service.list_query().where(FaultInjection.id == fault.id))).one()
    return _fault(row)


@router.post("/faults/{fault_id}/clear", response_model=FaultRead)
async def clear(fault_id: int, request: Request, db: DbSession, actor: Operator):
    fault = await db.get(FaultInjection, fault_id)
    if fault is None:
        raise NotFoundError("Fault not found")
    await service.clear(db, fault, actor, request)
    await db.commit()
    row = (await db.execute(service.list_query().where(FaultInjection.id == fault_id))).one()
    return _fault(row)
