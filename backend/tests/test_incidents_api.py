from __future__ import annotations

from tests.test_detection import inject


async def make_incident(client, login, cycles, server_id):
    await inject(client, login, server_id, "memory_exhaustion", "critical")
    await cycles(2)
    return (await client.get("/api/v1/incidents", headers=await login())).json()["items"][0]


async def test_lifecycle_acknowledge_investigate_resolve_close(client, login, cycles, core_server):
    item = await make_incident(client, login, cycles, core_server.id)
    h = await login("responder")
    base = f"/api/v1/incidents/{item['id']}"

    ack = (await client.post(f"{base}/acknowledge", headers=h)).json()
    assert ack["status"] == "acknowledged" and ack["assignee"]["email"] == "responder@urbanbank.demo"
    assert ack["acknowledged_at"] is not None
    assert (await client.post(f"{base}/acknowledge", headers=h)).status_code == 409

    inv = await client.post(f"{base}/transition", headers=h, json={"status": "investigating", "note": "checking"})
    assert inv.json()["status"] == "investigating"
    bad = await client.post(f"{base}/transition", headers=h, json={"status": "detected"})
    assert bad.status_code == 409 and bad.json()["error"]["code"] == "invalid_transition"

    note = await client.post(f"{base}/notes", headers=h, json={"body": "OOM killer logs show batch job leak"})
    assert note.status_code == 201

    engineer = (await client.get("/api/v1/users/directory", headers=h)).json()
    eng = next(u for u in engineer if u["role"] == "engineer")
    assigned = await client.post(f"{base}/assign", headers=h, json={"assignee_id": eng["id"]})
    assert assigned.json()["assignee"]["id"] == eng["id"]

    short = await client.post(f"{base}/resolve", headers=h, json={"summary": "ok"})
    assert short.status_code == 422
    res = await client.post(f"{base}/resolve", headers=h, json={"summary": "Restarted batch job manually"})
    body = res.json()
    assert body["status"] == "resolved" and not body["resolved_by_recovery"]
    assert body["time_to_resolve_seconds"] is not None and body["time_to_resolve_seconds"] >= 0

    closed = await client.post(f"{base}/close", headers=h)
    assert closed.json()["status"] == "closed" and closed.json()["allowed_transitions"] == []
    assert (await client.post(f"{base}/notes", headers=h, json={"body": "late"})).status_code == 409

    kinds = [e["kind"] for e in (await client.get(f"{base}/timeline", headers=h)).json()]
    assert kinds[0] == "detected"
    assert {"status_changed", "assigned", "note"} <= set(kinds)

    audit = (await client.get("/api/v1/audit?entity_type=incident", headers=h)).json()
    actions = {a["action"] for a in audit["items"]}
    assert {"incident.opened", "incident.acknowledged", "incident.resolved", "incident.closed"} <= actions


async def test_incident_filters_search_sort_and_pagination(client, login, cycles, session, core_server):
    from sqlalchemy import select

    from app.models import Server

    servers = list((await session.execute(select(Server).order_by(Server.id).limit(3))).scalars())
    for server, scenario in zip(servers, ["cpu_saturation", "server_crash", "disk_critical"], strict=True):
        await inject(client, login, server.id, scenario, "critical")
    await cycles(2)
    h = await login("observer")

    page = (await client.get("/api/v1/incidents?page_size=2&sort=-severity", headers=h)).json()
    assert page["meta"] == {"page": 1, "page_size": 2, "total": 3, "pages": 2}
    assert len(page["items"]) == 2

    crash = (await client.get("/api/v1/incidents?category=server_crash", headers=h)).json()
    assert crash["meta"]["total"] == 1
    by_ref = (await client.get(f"/api/v1/incidents?q={crash['items'][0]['reference']}", headers=h)).json()
    assert by_ref["meta"]["total"] == 1
    by_host = (await client.get(f"/api/v1/incidents?q={servers[0].hostname}", headers=h)).json()
    assert by_host["meta"]["total"] == 1
    sev = (await client.get("/api/v1/incidents?severity=critical&status=detected", headers=h)).json()
    assert sev["meta"]["total"] == 3
    assert (await client.get("/api/v1/incidents?sort=bogus", headers=h)).status_code == 422
    assert (await client.get("/api/v1/incidents/INC-99999", headers=h)).status_code == 404


async def test_alerts_listing_and_acknowledge(client, login, cycles, core_server):
    await inject(client, login, core_server.id, "server_crash", "critical")
    await cycles(2)
    h = await login("responder")
    firing = (await client.get("/api/v1/alerts?status=firing", headers=h)).json()
    assert firing["meta"]["total"] == 3
    assert firing["items"][0]["severity"] == "critical"
    assert all(a["incident_reference"] for a in firing["items"])
    summary = (await client.get("/api/v1/alerts/summary", headers=h)).json()
    assert summary["firing"] == 3 and summary["firing_by_severity"]["critical"] == 2
    alert_id = firing["items"][0]["id"]
    assert (await client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=h)).status_code == 200
    assert (await client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=h)).status_code == 409


async def test_alert_rule_management(client, login):
    rules = (await client.get("/api/v1/alert-rules", headers=await login("observer"))).json()
    cpu = next(r for r in rules if r["key"] == "cpu_high")
    heartbeat = next(r for r in rules if r["key"] == "heartbeat_lost")
    url = f"/api/v1/alert-rules/{cpu['id']}"
    assert (await client.patch(url, headers=await login("responder"), json={"threshold": 80})).status_code == 403
    r = await client.patch(url, headers=await login("engineer"), json={"threshold": 85, "consecutive_samples": 3})
    assert r.status_code == 200 and r.json()["threshold"] == 85
    assert (await client.patch(url, headers=await login("engineer"), json={"threshold": 150})).status_code == 409
    hb = await client.patch(f"/api/v1/alert-rules/{heartbeat['id']}", headers=await login("engineer"),
                            json={"threshold": 1})
    assert hb.status_code == 409
