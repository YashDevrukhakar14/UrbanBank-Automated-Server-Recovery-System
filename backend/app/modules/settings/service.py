"""Runtime-tunable configuration stored in the `settings` table."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models import Setting, User
from app.models.enums import Severity


@dataclass(frozen=True)
class SettingSpec:
    key: str
    default: Any
    description: str
    kind: str  # bool | int | float | enum
    choices: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None


SPECS: dict[str, SettingSpec] = {
    s.key: s
    for s in [
        SettingSpec("recovery.auto_execute_enabled", False,
                    "Run runbooks marked auto-execute as soon as a matching incident opens.", "bool"),
        SettingSpec("incidents.min_severity", Severity.high.value,
                    "Minimum alert severity that opens an incident. Lower-severity alerts only notify.",
                    "enum", choices=(Severity.critical.value, Severity.high.value, Severity.medium.value)),
        SettingSpec("monitoring.paused", False,
                    "Pause the simulated agents (no new samples, no detection).", "bool"),
    ]
}

# Internal keys written by the worker; never user-editable.
WORKER_HEARTBEAT_KEY = "worker.heartbeat"


def _validate(spec: SettingSpec, value: Any) -> Any:
    if spec.kind == "bool" and not isinstance(value, bool):
        raise AppError(f"{spec.key} must be a boolean", code="validation_error")
    if spec.kind == "enum" and value not in spec.choices:
        raise AppError(f"{spec.key} must be one of {', '.join(spec.choices)}", code="validation_error")
    if spec.kind in {"int", "float"}:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise AppError(f"{spec.key} must be a number", code="validation_error")
        if spec.minimum is not None and value < spec.minimum:
            raise AppError(f"{spec.key} must be >= {spec.minimum}", code="validation_error")
        if spec.maximum is not None and value > spec.maximum:
            raise AppError(f"{spec.key} must be <= {spec.maximum}", code="validation_error")
    return value


async def get_value(session: AsyncSession, key: str) -> Any:
    row = await session.get(Setting, key)
    if row is not None:
        return row.value
    spec = SPECS.get(key)
    return spec.default if spec else None


async def get_all(session: AsyncSession) -> list[dict]:
    rows = {s.key: s for s in (await session.execute(select(Setting).where(Setting.key.in_(SPECS)))).scalars()}
    out = []
    for key, spec in SPECS.items():
        row = rows.get(key)
        out.append({
            "key": key,
            "value": row.value if row else spec.default,
            "default": spec.default,
            "description": spec.description,
            "kind": spec.kind,
            "choices": list(spec.choices),
            "updated_at": row.updated_at if row else None,
        })
    return out


async def set_value(session: AsyncSession, key: str, value: Any, actor: User | None) -> Any:
    spec = SPECS.get(key)
    if spec is None:
        raise NotFoundError(f"Unknown setting '{key}'")
    value = _validate(spec, value)
    row = await session.get(Setting, key)
    if row is None:
        row = Setting(key=key, value=value, updated_by_id=actor.id if actor else None)
        session.add(row)
    else:
        row.value = value
        row.updated_by_id = actor.id if actor else None
    return value


async def write_internal(session: AsyncSession, key: str, value: Any) -> None:
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
