from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import Permission
from app.models import User
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, require_permission
from app.modules.settings import service

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingWrite(BaseModel):
    value: Any


@router.get("")
async def list_settings(_: CurrentUser, db: DbSession) -> dict:
    cfg = get_settings()
    return {
        "runtime": await service.get_all(db),
        # Read-only deployment configuration (from environment). No secrets.
        "environment": {
            "app_env": cfg.app_env,
            "version": cfg.app_version,
            "monitor_interval_seconds": cfg.monitor_interval_seconds,
            "sim_time_scale": cfg.sim_time_scale,
            "raw_retention_days": cfg.raw_retention_days,
            "hourly_retention_days": cfg.hourly_retention_days,
            "audit_retention_days": cfg.audit_retention_days,
            "recovery_adapter": cfg.recovery_adapter,
            "access_token_ttl_minutes": cfg.access_token_ttl_minutes,
            "database": "postgresql" if not cfg.is_sqlite else "sqlite",
        },
    }


@router.put("/{key}")
async def put_setting(
    key: str, body: SettingWrite, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.settings_manage)),
) -> dict:
    before = await service.get_value(db, key)
    value = await service.set_value(db, key, body.value, actor)
    audit.record(db, action="setting.updated", entity_type="setting", entity_id=key,
                 summary=f"Setting {key} changed from {before!r} to {value!r}", actor=actor, request=request)
    await db.commit()
    return {"key": key, "value": value}
