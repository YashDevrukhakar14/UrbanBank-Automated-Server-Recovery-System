from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.errors import AuthenticationError, ConflictError, NotFoundError, RateLimitedError
from app.core.ratelimit import SlidingWindowLimiter
from app.core.security import COOKIE_NAME, Permission, create_access_token, hash_password, verify_password
from app.models import User
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, client_ip, require_permission
from app.modules.auth.schemas import LoginRequest, LoginResponse, UserBrief, UserCreate, UserRead, UserUpdate

router = APIRouter(tags=["auth"])
login_limiter = SlidingWindowLimiter(get_settings().login_rate_limit_per_minute)

# Constant-time-ish behaviour for unknown emails: still run one bcrypt verify.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


@router.post("/auth/login", response_model=LoginResponse)
async def login(body: LoginRequest, request: Request, response: Response, db: DbSession) -> LoginResponse:
    key = f"{client_ip(request)}:{body.email.lower()}"
    if not login_limiter.hit(key):
        raise RateLimitedError("Too many login attempts. Try again in a minute.")

    user = (await db.execute(select(User).where(func.lower(User.email) == body.email.lower()))).scalar_one_or_none()
    valid = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid or not user.is_active:
        audit.record(db, action="auth.login_failed", entity_type="user", entity_id=None,
                     summary=f"Failed login for {body.email}", request=request)
        await db.commit()
        raise AuthenticationError("Invalid email or password")

    user.last_login_at = datetime.now(UTC)
    token, expires = create_access_token(user.id, user.role)
    audit.record(db, action="auth.login", entity_type="user", entity_id=user.id,
                 summary=f"{user.email} signed in", actor=user, request=request)
    await db.commit()

    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, secure=settings.cookie_secure, samesite="strict",
        max_age=settings.access_token_ttl_minutes * 60, path="/",
    )
    return LoginResponse(user=UserRead.model_validate(user), access_token=token, expires_at=expires)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> Response:
    response.delete_cookie(COOKIE_NAME, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/auth/me", response_model=UserRead)
async def me(user: CurrentUser) -> User:
    return user


@router.get("/users/directory", response_model=list[UserBrief])
async def directory(_: CurrentUser, db: DbSession) -> list[User]:
    """Active users, for assignment pickers."""
    stmt = select(User).where(User.is_active.is_(True)).order_by(User.full_name)
    return list((await db.execute(stmt)).scalars())


@router.get("/users", response_model=list[UserRead],
            dependencies=[Depends(require_permission(Permission.users_manage))])
async def list_users(db: DbSession) -> list[User]:
    return list((await db.execute(select(User).order_by(User.id))).scalars())


@router.post("/users", response_model=UserRead, status_code=201)
async def create_user(
    body: UserCreate, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.users_manage)),
) -> User:
    exists = (await db.execute(select(User.id).where(func.lower(User.email) == body.email.lower()))).first()
    if exists:
        raise ConflictError("A user with this email already exists")
    user = User(email=body.email.lower(), full_name=body.full_name, role=body.role.value,
                password_hash=hash_password(body.password))
    db.add(user)
    await db.flush()
    audit.record(db, action="user.created", entity_type="user", entity_id=user.id,
                 summary=f"Created user {user.email} ({user.role})", actor=actor, request=request)
    await db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserRead)
async def update_user(
    user_id: int, body: UserUpdate, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.users_manage)),
) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.id == actor.id and (body.role not in (None, user.role) or body.is_active is False):
        raise ConflictError("You cannot change your own role or deactivate yourself")
    changes = body.model_dump(exclude_unset=True, exclude={"password"})
    for field, value in changes.items():
        setattr(user, field, value.value if hasattr(value, "value") else value)
    if body.password:
        user.password_hash = hash_password(body.password)
        changes["password"] = "reset"  # noqa: S105 - audit marker, not a secret
    audit.record(db, action="user.updated", entity_type="user", entity_id=user.id,
                 summary=f"Updated user {user.email}", actor=actor, detail={"changes": list(changes)},
                 request=request)
    await db.commit()
    return user
