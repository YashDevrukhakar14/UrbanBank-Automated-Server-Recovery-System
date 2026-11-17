"""Authentication and authorization dependencies."""

from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security import COOKIE_NAME, CSRF_HEADER, CSRF_VALUE, Permission, decode_access_token, has_permission
from app.db.session import get_db
from app.models import User

DbSession = Annotated[AsyncSession, Depends(get_db)]

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def get_current_user(request: Request, db: DbSession) -> User:
    token: str | None = None
    via_cookie = False
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    elif COOKIE_NAME in request.cookies:
        token = request.cookies[COOKIE_NAME]
        via_cookie = True
    if not token:
        raise AuthenticationError("Authentication required")

    # CSRF mitigation for cookie sessions: browsers cannot attach this header
    # cross-origin without a CORS preflight we do not allow.
    if (via_cookie and request.method not in _SAFE_METHODS
            and request.headers.get(CSRF_HEADER, "").lower() != CSRF_VALUE):
        raise PermissionDeniedError("Missing CSRF header", code="csrf_failed")

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("Session expired or invalid") from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Account disabled or removed")
    request.state.user = user
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(permission: Permission):
    async def _checker(user: CurrentUser) -> User:
        if not has_permission(user.role, permission):
            raise PermissionDeniedError(f"Your role does not grant '{permission.value}'")
        return user

    return _checker


def client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return request.client.host if request.client else None
