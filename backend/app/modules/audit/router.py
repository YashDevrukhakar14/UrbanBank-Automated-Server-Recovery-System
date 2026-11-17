from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from app.core.pagination import Page, PageParams, paginate
from app.modules.audit import service
from app.modules.auth.deps import CurrentUser, DbSession

router = APIRouter(tags=["audit"])


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    actor_label: str
    action: str
    entity_type: str
    entity_id: str | None
    summary: str
    detail: dict
    ip_address: str | None
    request_id: str | None
    created_at: datetime


@router.get("/audit", response_model=Page[AuditRead])
async def list_audit(
    _: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
    action: Annotated[str | None, Query(max_length=60)] = None,
    entity_type: Annotated[str | None, Query(max_length=40)] = None,
    actor: Literal["system", "users"] | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    since: datetime | None = None,
):
    stmt = service.list_query(action=action, entity_type=entity_type, actor=actor, q=q, since=since)
    rows, meta = await paginate(db, stmt, params)
    return Page(items=[AuditRead.model_validate(r) for r in rows], meta=meta)
