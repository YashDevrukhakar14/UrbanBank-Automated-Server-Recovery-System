"""Audit trail: who did what, when. Writes are added to the caller's transaction."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import Request
from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.models import AuditEvent, User


def record(
    session: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: Any,
    summary: str,
    actor: User | None = None,
    detail: dict | None = None,
    request: Request | None = None,
) -> AuditEvent:
    ip = None
    if request is not None:
        from app.modules.auth.deps import client_ip

        ip = client_ip(request)
    event = AuditEvent(
        actor_id=actor.id if actor else None,
        actor_label=actor.email if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=None if entity_id is None else str(entity_id),
        summary=summary[:300],
        detail=detail or {},
        ip_address=ip,
        request_id=request_id_ctx.get(),
    )
    session.add(event)
    return event


def list_query(
    *,
    action: str | None = None,
    entity_type: str | None = None,
    actor: str | None = None,
    q: str | None = None,
    since: datetime | None = None,
) -> Select:
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    if actor == "system":
        stmt = stmt.where(AuditEvent.actor_id.is_(None))
    elif actor == "users":
        stmt = stmt.where(AuditEvent.actor_id.is_not(None))
    if since:
        stmt = stmt.where(AuditEvent.created_at >= since)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(AuditEvent.summary.ilike(like), AuditEvent.actor_label.ilike(like)))
    return stmt
