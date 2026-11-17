"""Liveness, readiness and real platform (not simulated) process statistics."""

from __future__ import annotations

import os
import time
from datetime import UTC, datetime

import psutil
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine
from app.modules.auth.deps import CurrentUser, DbSession
from app.modules.dashboard.router import worker_state
from app.modules.settings import service as settings_service

router = APIRouter(prefix="/health", tags=["health"])
_STARTED = time.time()
_PROCESS = psutil.Process(os.getpid())


@router.get("/live")
async def live() -> dict:
    return {"status": "ok"}


@router.get("/ready")
async def ready(db: DbSession):
    checks: dict[str, dict] = {}
    try:
        started = time.perf_counter()
        await db.execute(text("SELECT 1"))
        checks["database"] = {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 2)}
    except Exception as exc:  # pragma: no cover - exercised in deployment
        checks["database"] = {"status": "error", "error": type(exc).__name__}
    try:
        heartbeat = await settings_service.get_value(db, settings_service.WORKER_HEARTBEAT_KEY)
        checks["worker"] = worker_state(heartbeat, get_settings().monitor_interval_seconds)
    except Exception:  # pragma: no cover
        checks["worker"] = {"status": "unknown"}
    ok = checks["database"]["status"] == "ok"
    # The worker is reported but not required: the API can serve history without it.
    return JSONResponse(status_code=200 if ok else 503,
                        content={"status": "ready" if ok else "not_ready", "checks": _jsonable(checks)})


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, datetime):
        return value.isoformat()
    return value


@router.get("/platform")
async def platform(_: CurrentUser) -> dict:
    """Real measurements of this API process and its connection pool."""
    settings = get_settings()
    pool = get_engine().pool
    pool_info = {"class": type(pool).__name__}
    for attr in ("size", "checkedout", "overflow", "checkedin"):
        fn = getattr(pool, attr, None)
        if callable(fn):
            pool_info[attr] = fn()
    with _PROCESS.oneshot():
        mem = _PROCESS.memory_info()
        return {
            "source": "real",
            "service": "api",
            "version": settings.app_version,
            "environment": settings.app_env,
            "pid": _PROCESS.pid,
            "uptime_seconds": round(time.time() - _STARTED, 1),
            "process_cpu_percent": _PROCESS.cpu_percent(interval=None),
            "process_rss_bytes": mem.rss,
            "threads": _PROCESS.num_threads(),
            "host_cpu_percent": psutil.cpu_percent(interval=None),
            "host_memory_percent": psutil.virtual_memory().percent,
            "database_dialect": get_engine().dialect.name,
            "db_pool": pool_info,
            "checked_at": datetime.now(UTC).isoformat(),
        }
