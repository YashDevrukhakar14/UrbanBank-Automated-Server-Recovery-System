"""Health, inventory, dashboard, analytics, settings, search and migrations."""

from __future__ import annotations

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, select

from app.db.base import Base
from app.models import Incident, MetricHourly
from app.seed import seed_history
from tests.test_detection import inject


async def test_health_endpoints(client):
    assert (await client.get("/api/v1/health/live")).json() == {"status": "ok"}
    ready = await client.get("/api/v1/health/ready")
    assert ready.status_code == 200 and ready.json()["checks"]["database"]["status"] == "ok"
    assert ready.json()["checks"]["worker"]["status"] == "unknown"
    assert ready.headers["x-content-type-options"] == "nosniff"
    assert ready.headers["x-frame-options"] == "DENY"


async def test_prometheus_metrics_exposed(client, login):
    await client.get("/api/v1/branches", headers=await login())
    body = (await client.get("/metrics")).text
    assert "http_request_duration_seconds" in body
    assert 'handler="/api/v1/branches"' in body


async def test_platform_stats_are_real_and_labelled(client, login):
    data = (await client.get("/api/v1/health/platform", headers=await login())).json()
    assert data["source"] == "real" and data["process_rss_bytes"] > 0


async def test_inventory_endpoints(client, login, cycles, core_server):
    await cycles(2)
    h = await login("observer")
    branches = (await client.get("/api/v1/branches", headers=h)).json()
    assert len(branches) == 12 and sum(b["servers_total"] for b in branches) == 54
    assert all(b["status"] == "healthy" for b in branches)
    assert all(b["availability_24h"] == 1.0 for b in branches)

    detail = (await client.get(f"/api/v1/branches/{core_server.branch_id}", headers=h)).json()
    assert detail["code"] == "PUN-SHV" and len(detail["servers"]) == 4
    assert all(s["latest"] is not None for s in detail["servers"])

    servers = (await client.get("/api/v1/servers?page_size=10&role=database", headers=h)).json()
    assert servers["meta"]["total"] == 13 and len(servers["items"]) == 10

    server = (await client.get(f"/api/v1/servers/{core_server.id}", headers=h)).json()
    assert server["services"][0] == {"name": "core-banking-api", "port": 8443, "critical": True, "status": "up"}
    series = (await client.get(f"/api/v1/servers/{core_server.id}/metrics?window=1h", headers=h)).json()
    assert series["resolution"] == "raw" and len(series["points"]) == 2 and series["source"] == "Simulated agent"
    hourly = (await client.get(f"/api/v1/servers/{core_server.id}/metrics?window=24h", headers=h)).json()
    assert hourly["resolution"] == "hourly" and hourly["points"][-1]["available"] == 1.0
    assert (await client.get("/api/v1/servers/9999", headers=h)).status_code == 404
    assert (await client.get(f"/api/v1/servers/{core_server.id}/metrics?window=99y", headers=h)).status_code == 422


async def test_dashboard_overview_reflects_live_state(client, login, cycles, core_server):
    h = await login("observer")
    await cycles(1)
    calm = (await client.get("/api/v1/dashboard/overview", headers=h)).json()
    assert calm["overall_status"] == "operational" and calm["servers"]["healthy"] == 54
    assert calm["worker"]["status"] == "running"
    await inject(client, login, core_server.id, "server_crash", "critical")
    await cycles(2)
    hot = (await client.get("/api/v1/dashboard/overview", headers=h)).json()
    assert hot["overall_status"] == "outage"
    assert hot["servers"]["unavailable"] == 1 and hot["branches"]["unavailable"] == 1
    assert hot["incidents"]["open_by_severity"] == {"critical": 1}
    assert hot["events"][0]["kind"] in {"detected", "alert_linked"} or hot["events"]


async def test_search(client, login, cycles, core_server):
    h = await login("observer")
    res = (await client.get("/api/v1/search?q=pun-shv", headers=h)).json()
    assert any(s["hostname"] == "pun-shv-core-01" for s in res["servers"])
    assert (await client.get("/api/v1/search?q=Pune", headers=h)).json()["branches"][0]["code"] == "PUN-SHV"


async def test_analytics_empty_window_reports_null_not_100(client, login):
    data = (await client.get("/api/v1/analytics/reliability?window=24h", headers=await login())).json()
    assert data["availability"]["overall"] is None
    assert data["mttd_seconds"] is None and data["mttr_seconds"] is None
    assert data["recovery"]["success_rate"] is None


async def test_analytics_with_seeded_history(client, login, session):
    from app.models import Server

    servers = list((await session.execute(select(Server))).scalars())
    planned = await seed_history(session, servers, days=3)
    await session.commit()
    assert planned > 0
    data = (await client.get("/api/v1/analytics/reliability?window=7d", headers=await login())).json()
    overall = data["availability"]["overall"]
    assert 0.9 < overall < 1.0
    totals = (await session.execute(select(func.sum(MetricHourly.available_samples),
                                           func.sum(MetricHourly.samples)))).one()
    assert overall == pytest.approx(totals[0] / totals[1], abs=1e-6)
    assert data["incidents"]["detected"] == (await session.execute(select(func.count(Incident.id)))).scalar_one()
    assert data["incidents"]["origin"] == {"seed": data["incidents"]["detected"]}
    assert data["mttd_seconds"] > 0 and data["mttr_seconds"] > data["mttd_seconds"]
    assert 0 < data["recovery"]["success_rate"] <= 1


async def test_settings_management(client, login):
    admin = await login("admin")
    current = (await client.get("/api/v1/settings", headers=admin)).json()
    keys = {s["key"] for s in current["runtime"]}
    assert "recovery.auto_execute_enabled" in keys and "secret_key" not in str(current).lower()
    bad = await client.put("/api/v1/settings/incidents.min_severity", headers=admin, json={"value": "nonsense"})
    assert bad.status_code == 400
    unknown = await client.put("/api/v1/settings/does.not.exist", headers=admin, json={"value": 1})
    assert unknown.status_code == 404
    engineer = await client.put("/api/v1/settings/monitoring.paused", headers=await login("engineer"),
                                json={"value": True})
    assert engineer.status_code == 403


async def test_auto_recovery_when_enabled(client, login, cycles, recovery, session_factory, core_server):
    admin = await login("admin")
    await client.put("/api/v1/settings/recovery.auto_execute_enabled", headers=admin, json={"value": True})
    runbooks = (await client.get("/api/v1/runbooks", headers=admin)).json()
    restart = next(r for r in runbooks if r["key"] == "restart-service")
    await client.patch(f"/api/v1/runbooks/{restart['id']}", headers=await login("engineer"),
                       json={"auto_execute": True})
    await inject(client, login, core_server.id, "service_unavailable", "critical")
    report = (await cycles(1))[0]
    assert report.auto_recoveries == 1
    await recovery.run_pending()
    async with session_factory() as s:
        incident = (await s.execute(select(Incident))).scalar_one()
        assert incident.status == "resolved" and incident.resolved_by_recovery


async def test_validation_error_envelope_shape(client):
    r = await client.post("/api/v1/auth/login", json={"email": "not-an-email"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert isinstance(r.json()["error"]["details"], list)


async def test_migrations_match_models(tmp_path):
    """alembic upgrade head on an empty DB produces exactly the ORM schema."""
    from alembic.config import Config

    from alembic import command
    from app.db.session import build_engine

    url = f"sqlite+aiosqlite:///{tmp_path / 'migrate.db'}"
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = url
    import asyncio

    await asyncio.to_thread(command.upgrade, cfg, "head")
    engine = build_engine(url)
    async with engine.connect() as conn:
        diff = await conn.run_sync(lambda c: compare_metadata(MigrationContext.configure(c), Base.metadata))
    await engine.dispose()
    assert diff == []
