"""Unit tests for Settings production guards and recovery adapter allowlisting."""

from __future__ import annotations

import httpx
import pytest

from app.core.config import INSECURE_DEFAULT_SECRET, Settings
from app.models import Server
from app.modules.recovery.adapters import AllowlistedHttpAdapter, StepContext, adapter_for


def test_settings_production_guards_reject_insecure_defaults():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            app_env="production",
            secret_key=INSECURE_DEFAULT_SECRET,
            database_url="postgresql+asyncpg://u:p@localhost:5432/db",
        )

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            app_env="staging",
            secret_key="too-short",
            database_url="postgresql+asyncpg://u:p@localhost:5432/db",
        )

    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            app_env="production",
            secret_key="x" * 32,
            database_url="sqlite+aiosqlite:///./test.db",
        )

    valid = Settings(
        app_env="production",
        secret_key="x" * 32,
        database_url="postgresql+asyncpg://u:p@localhost:5432/db",
    )
    assert valid.app_env == "production" and not valid.is_sqlite


def test_allowlisted_http_adapter_requires_base_url():
    settings = Settings(recovery_adapter="allowlisted_http", recovery_http_base_url="")
    with pytest.raises(ValueError, match="RECOVERY_HTTP_BASE_URL"):
        AllowlistedHttpAdapter(settings)


async def test_allowlisted_http_adapter_enforces_action_allowlist(session, core_server):
    seen_requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"status": "ok"})

    settings = Settings(
        recovery_adapter="allowlisted_http",
        recovery_http_base_url="https://agent-gateway.internal",
        recovery_http_allowlist="restart_service, check_connectivity",
    )
    adapter = AllowlistedHttpAdapter(settings, transport=httpx.MockTransport(handler))
    ctx = StepContext(time_scale=1.0, timeout_seconds=5.0, execution_id=42)

    blocked = await adapter.execute(session, core_server, "reboot_server", ctx)
    assert not blocked.ok
    assert "not allowlisted" in blocked.detail
    assert seen_requests == []

    allowed = await adapter.execute(session, core_server, "restart_service", ctx)
    assert allowed.ok
    assert "HTTP 200" in allowed.detail
    assert seen_requests == [f"POST /agents/{core_server.hostname}/actions/restart_service"]


def test_adapter_for_returns_none_for_real_agent_when_simulation_only():
    real_server = Server(
        id=999,
        branch_id=1,
        hostname="real-host-01",
        role="core-banking",
        ip_address="10.0.0.1",
        agent_type="http",
        seed="seed",
    )
    settings = Settings(recovery_adapter="simulation")
    assert adapter_for(real_server, settings, {}) is None
