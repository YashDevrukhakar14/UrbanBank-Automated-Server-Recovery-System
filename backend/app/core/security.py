"""Password hashing, JWT handling and the role/permission model."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum

import bcrypt
import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"
COOKIE_NAME = "ub_session"
CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "urbanbank"


class Role(StrEnum):
    admin = "admin"
    engineer = "engineer"
    responder = "responder"
    observer = "observer"


ROLE_RANK: dict[Role, int] = {Role.observer: 0, Role.responder: 1, Role.engineer: 2, Role.admin: 3}

ROLE_LABELS: dict[Role, str] = {
    Role.admin: "Administrator",
    Role.engineer: "Infrastructure Engineer",
    Role.responder: "Incident Responder",
    Role.observer: "Read-only Observer",
}


class Permission(StrEnum):
    incidents_manage = "incidents:manage"
    recovery_execute = "recovery:execute"
    simulation_run = "simulation:run"
    alert_rules_manage = "alert_rules:manage"
    runbooks_manage = "runbooks:manage"
    settings_manage = "settings:manage"
    users_manage = "users:manage"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.admin: frozenset(Permission),
    Role.engineer: frozenset({
        Permission.incidents_manage, Permission.recovery_execute, Permission.simulation_run,
        Permission.alert_rules_manage, Permission.runbooks_manage,
    }),
    Role.responder: frozenset({Permission.incidents_manage, Permission.recovery_execute}),
    Role.observer: frozenset(),
}


def has_permission(role: str, permission: Permission) -> bool:
    try:
        return permission in ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return False


def role_at_least(role: str, minimum: str) -> bool:
    try:
        return ROLE_RANK[Role(role)] >= ROLE_RANK[Role(minimum)]
    except ValueError:
        return False


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


def create_access_token(user_id: int, role: str) -> tuple[str, datetime]:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_ttl_minutes)
    payload = {"sub": str(user_id), "role": role, "exp": expires, "iat": datetime.now(UTC), "typ": "access"}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), expires


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return payload
