"""RESPOND -> RECOVER -> VERIFY, including failure, retry, timeout and escalation."""

from __future__ import annotations

from sqlalchemy import select

from app.models import Alert, FaultInjection, Incident, RecoveryExecution, Runbook
from tests.test_detection import inject


async def runbook_id(session, key):
    return (await session.execute(select(Runbook.id).where(Runbook.key == key))).scalar_one()


async def open_incident(client, login, cycles, server_id, scenario, behavior="recoverable", severity="critical"):
    await inject(client, login, server_id, scenario, severity, behavior)
    await cycles(2)
    page = (await client.get("/api/v1/incidents?open_only=true", headers=await login())).json()
    assert page["meta"]["total"] == 1
    return page["items"][0]


async def test_verified_recovery_resolves_incident(client, login, cycles, recovery, session, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "service_unavailable")
    rb = await runbook_id(session, "restart-service")
    h = await login("responder")

    r = await client.post(f"/api/v1/incidents/{item['id']}/recovery", headers=h, json={"runbook_id": rb})
    assert r.status_code == 202 and r.json()["status"] == "pending"
    assert (await client.get(f"/api/v1/incidents/{item['id']}", headers=h)).json()["status"] == "recovery_in_progress"

    done = await recovery.run_pending()
    assert len(done) == 1

    detail = (await client.get(f"/api/v1/incidents/{item['reference']}", headers=h)).json()
    assert detail["status"] == "resolved" and detail["resolved_by_recovery"]
    execution = detail["executions"][0]
    assert execution["status"] == "succeeded"
    assert execution["verification"]["passed"] and execution["verification"]["breached_rules"] == []
    assert [s["ok"] for s in execution["step_results"]] == [True, True, True]
    assert all(a["status"] == "resolved" for a in detail["alerts"])

    timeline = (await client.get(f"/api/v1/incidents/{item['id']}/timeline", headers=h)).json()
    kinds = [e["kind"] for e in timeline]
    assert kinds.index("detected") < kinds.index("recovery_started") < kinds.index("recovery_succeeded")

    report = (await cycles(2))[-1]
    assert not report.incidents_opened  # healthy again, nothing re-detected
    server = (await client.get(f"/api/v1/servers/{core_server.id}", headers=h)).json()
    assert server["status"] == "healthy" and server["active_fault"] is None


async def test_failed_recovery_retries_then_escalates(client, login, cycles, recovery, session_factory, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "service_unavailable", "unrecoverable")
    async with session_factory() as s:
        rb = await runbook_id(s, "restart-service")
    r = await client.post(f"/api/v1/incidents/{item['id']}/recovery", headers=await login("responder"),
                          json={"runbook_id": rb})
    assert r.status_code == 202

    done = await recovery.run_pending()
    assert len(done) == 3  # max_attempts for restart-service

    async with session_factory() as s:
        executions = list((await s.execute(select(RecoveryExecution).order_by(RecoveryExecution.attempt))).scalars())
        assert [e.attempt for e in executions] == [1, 2, 3]
        assert {e.status for e in executions} == {"failed"}
        assert [e.trigger for e in executions] == ["manual", "retry", "retry"]
        assert "verification failed" in executions[-1].error
        incident = await s.get(Incident, item["id"])
        assert incident.status == "investigating" and incident.escalated
        assert incident.resolved_at is None  # never reported as recovered
        fault = (await s.execute(select(FaultInjection))).scalar_one()
        assert fault.status == "active"
        firing = (await s.execute(select(Alert).where(Alert.status == "firing"))).scalars().all()
        assert firing


async def test_timeout_is_recorded_and_escalated(client, login, cycles, recovery, session_factory, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "disk_critical", "timeout")
    async with session_factory() as s:
        rb = await runbook_id(s, "disk-cleanup")
    await client.post(f"/api/v1/incidents/{item['id']}/recovery", headers=await login("responder"),
                      json={"runbook_id": rb})
    await recovery.run_pending()
    async with session_factory() as s:
        statuses = list((await s.execute(select(RecoveryExecution.status))).scalars())
        assert statuses == ["timed_out", "timed_out"]
        incident = await s.get(Incident, item["id"])
        assert incident.escalated and incident.status == "investigating"


async def test_recovery_validation_and_authorization(client, login, cycles, session_factory, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "server_crash")
    async with session_factory() as s:
        restart = await runbook_id(s, "restart-service")
        power = await runbook_id(s, "power-cycle")
    url = f"/api/v1/incidents/{item['id']}/recovery"

    wrong = await client.post(url, headers=await login("responder"), json={"runbook_id": restart})
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "runbook_not_applicable"

    forbidden = await client.post(url, headers=await login("responder"), json={"runbook_id": power})
    assert forbidden.status_code == 403  # power-cycle requires engineer

    observer = await client.post(url, headers=await login("observer"), json={"runbook_id": power})
    assert observer.status_code == 403

    ok = await client.post(url, headers=await login("engineer"), json={"runbook_id": power})
    assert ok.status_code == 202
    duplicate = await client.post(url, headers=await login("engineer"), json={"runbook_id": power})
    assert duplicate.status_code == 409

    cancel = await client.post(f"/api/v1/recovery/executions/{ok.json()['id']}/cancel",
                               headers=await login("engineer"))
    assert cancel.status_code == 200 and cancel.json()["status"] == "cancelled"
    detail = (await client.get(f"/api/v1/incidents/{item['id']}", headers=await login())).json()
    assert detail["status"] == "investigating"


async def test_crash_recovered_by_power_cycle_restarts_uptime(client, login, cycles, recovery, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "server_crash")
    h = await login("engineer")
    before = (await client.get(f"/api/v1/servers/{core_server.id}", headers=h)).json()
    assert before["uptime_seconds"] is None and before["status"] == "unavailable"
    rb = next(r for r in (await client.get(f"/api/v1/incidents/{item['id']}", headers=h)).json()["runbooks"]
              if r["key"] == "power-cycle")
    assert rb["allowed"]
    await client.post(f"/api/v1/incidents/{item['id']}/recovery", headers=h, json={"runbook_id": rb["id"]})
    assert await recovery.run_pending()
    await cycles(1)
    after = (await client.get(f"/api/v1/servers/{core_server.id}", headers=h)).json()
    assert after["status"] == "healthy" and after["uptime_seconds"] is not None


async def test_runbook_listing_reports_success_rate(client, login, cycles, recovery, session, core_server):
    item = await open_incident(client, login, cycles, core_server.id, "service_unavailable")
    rb = await runbook_id(session, "restart-service")
    await client.post(f"/api/v1/incidents/{item['id']}/recovery", headers=await login("responder"),
                      json={"runbook_id": rb})
    await recovery.run_pending()
    runbooks = (await client.get("/api/v1/runbooks", headers=await login())).json()
    restart = next(r for r in runbooks if r["key"] == "restart-service")
    assert restart["executions_30d"] == 1 and restart["success_rate_30d"] == 1.0
    others = [r for r in runbooks if r["key"] != "restart-service"]
    assert all(r["success_rate_30d"] is None for r in others)  # no data, not 100%
