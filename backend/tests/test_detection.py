"""OBSERVE -> DETECT: monitoring cycles against injected faults."""

from __future__ import annotations

from sqlalchemy import func, select

from app.models import Alert, Incident, IncidentEvent, MetricHourly, MetricSample, Server


async def inject(client, login, server_id, scenario, severity="high", behavior="recoverable"):
    r = await client.post("/api/v1/simulation/faults", headers=await login("engineer"),
                          json={"server_id": server_id, "scenario": scenario, "severity": severity,
                                "recovery_behavior": behavior})
    assert r.status_code == 201, r.text
    return r.json()


async def test_healthy_fleet_produces_no_alerts(cycles, session_factory):
    reports = await cycles(4)
    assert reports[-1].servers == 54
    assert sum(r.alerts_opened for r in reports) == 0
    async with session_factory() as s:
        assert (await s.execute(select(func.count(MetricSample.id)))).scalar_one() == 4 * 54
        hourly = (await s.execute(select(func.sum(MetricHourly.samples)))).scalar_one()
        assert hourly == 4 * 54
        statuses = set((await s.execute(select(Server.status))).scalars())
        assert statuses == {"healthy"}


async def test_cpu_saturation_detected_after_consecutive_samples_without_duplicates(
        client, login, cycles, session_factory, core_server):
    fault = await inject(client, login, core_server.id, "cpu_saturation", "high")

    first = (await cycles(1))[0]
    assert first.alerts_opened == 0 and not first.incidents_opened  # needs 2 consecutive samples

    second = (await cycles(1))[0]
    assert second.alerts_opened == 1 and len(second.incidents_opened) == 1

    await cycles(3)
    async with session_factory() as s:
        alerts = list((await s.execute(select(Alert).where(Alert.server_id == core_server.id))).scalars())
        assert len(alerts) == 1, "alert must be deduplicated across cycles"
        assert alerts[0].occurrences == 4 and alerts[0].status == "firing"
        incidents = list((await s.execute(select(Incident))).scalars())
        assert len(incidents) == 1
        inc = incidents[0]
        assert (inc.category, inc.severity, inc.status) == ("cpu_saturation", "high", "detected")
        assert inc.fault_injection_id == fault["id"]
        assert inc.onset_at <= inc.detected_at
        server = await s.get(Server, core_server.id)
        assert server.status == "degraded"

    # The fault view links back to the incident it produced.
    detail = (await client.get(f"/api/v1/simulation/faults/{fault['id']}", headers=await login())).json()
    assert detail["incident_id"] == inc.id


async def test_crash_groups_alerts_into_one_critical_incident(client, login, cycles, session_factory, core_server):
    await inject(client, login, core_server.id, "server_crash", "critical")
    await cycles(3)
    async with session_factory() as s:
        incident = (await s.execute(select(Incident))).scalar_one()
        assert incident.category == "server_crash" and incident.severity == "critical"
        linked = (await s.execute(select(func.count(Alert.id)).where(Alert.incident_id == incident.id))).scalar_one()
        assert linked == 3  # heartbeat, service, health check (health needs 2 samples -> linked later)
        kinds = list((await s.execute(
            select(IncidentEvent.kind).where(IncidentEvent.incident_id == incident.id))).scalars())
        assert kinds[0] == "detected" and "alert_linked" in kinds
        server = await s.get(Server, core_server.id)
        assert server.status == "unavailable"
        latest = (await s.execute(select(MetricSample).where(MetricSample.server_id == core_server.id)
                                  .order_by(MetricSample.id.desc()).limit(1))).scalar_one()
        assert latest.cpu_percent is None and not latest.available


async def test_clearing_fault_resolves_alerts_but_keeps_incident_open(
        client, login, cycles, session_factory, core_server):
    fault = await inject(client, login, core_server.id, "disk_critical", "critical")
    await cycles(2)
    r = await client.post(f"/api/v1/simulation/faults/{fault['id']}/clear", headers=await login("engineer"))
    assert r.status_code == 200 and r.json()["status"] == "cleared"
    report = (await cycles(1))[0]
    assert report.alerts_resolved == 2
    async with session_factory() as s:
        incident = (await s.execute(select(Incident))).scalar_one()
        assert incident.status == "detected" and incident.conditions_cleared_at is not None
        assert (await s.get(Server, core_server.id)).status == "healthy"


async def test_one_active_fault_per_server(client, login, core_server):
    await inject(client, login, core_server.id, "cpu_saturation")
    r = await client.post("/api/v1/simulation/faults", headers=await login("engineer"),
                          json={"server_id": core_server.id, "scenario": "memory_exhaustion"})
    assert r.status_code == 409


async def test_medium_alerts_do_not_open_incident_by_default(client, login, cycles, session_factory, core_server):
    # Raise latency rule severity check: lower the min severity setting to medium makes it open.
    await inject(client, login, core_server.id, "health_check_timeout", "low")
    await client.put("/api/v1/settings/incidents.min_severity", headers=await login("admin"),
                     json={"value": "critical"})
    await cycles(4)
    async with session_factory() as s:
        assert (await s.execute(select(func.count(Incident.id)))).scalar_one() == 0
        firing = (await s.execute(select(func.count(Alert.id)).where(Alert.status == "firing"))).scalar_one()
        assert firing >= 1  # alerts still notify


async def test_paused_monitoring_skips_cycle(client, login, cycles, session_factory):
    await client.put("/api/v1/settings/monitoring.paused", headers=await login("admin"), json={"value": True})
    report = (await cycles(1))[0]
    assert report.skipped == "paused"
    async with session_factory() as s:
        assert (await s.execute(select(func.count(MetricSample.id)))).scalar_one() == 0


async def test_new_fault_on_server_with_open_incident_is_linked(client, login, cycles, session_factory, core_server):
    first = await inject(client, login, core_server.id, "disk_critical", "critical")
    await cycles(2)
    await client.post(f"/api/v1/simulation/faults/{first['id']}/clear", headers=await login("engineer"))
    await cycles(1)
    second = await inject(client, login, core_server.id, "service_unavailable", "critical")
    await cycles(1)
    async with session_factory() as s:
        incidents = list((await s.execute(select(Incident))).scalars())
        assert len(incidents) == 1  # grouped, not duplicated
        assert incidents[0].fault_injection_id == second["id"]
    fault = (await client.get(f"/api/v1/simulation/faults/{second['id']}", headers=await login())).json()
    assert fault["incident_id"] == incidents[0].id
