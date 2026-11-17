"""FastAPI application factory (API process only — no background jobs here)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import dispose_engine, get_engine
from app.modules.alerts.router import router as alerts_router
from app.modules.analytics.router import router as analytics_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.health.router import router as health_router
from app.modules.incidents.router import router as incidents_router
from app.modules.inventory.router import router as inventory_router
from app.modules.recovery.router import router as recovery_router
from app.modules.settings.router import router as settings_router
from app.modules.simulation.router import router as simulation_router

logger = logging.getLogger("urbanbank.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    get_engine()
    logger.info("API starting", extra={"env": settings.app_env, "version": settings.app_version})
    try:
        yield
    finally:
        await dispose_engine()
        logger.info("API stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)

    app = FastAPI(
        title="UrbanBank Reliability Platform API",
        description="Banking infrastructure monitoring, incident response and verified automated recovery. "
                    "Branch servers are simulated agents; see /api/v1/health/platform for real process metrics.",
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware)

    api = APIRouter(prefix="/api/v1")
    for router in (health_router, auth_router, dashboard_router, inventory_router, alerts_router,
                   incidents_router, recovery_router, simulation_router, analytics_router, audit_router,
                   settings_router):
        api.include_router(router)
    app.include_router(api)

    Instrumentator(
        excluded_handlers=["/metrics", "/api/v1/health/live"],
        should_group_status_codes=True,
    ).instrument(app, latency_lowr_buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5)).expose(
        app, endpoint="/metrics", include_in_schema=False
    )
    return app


app = create_app()
