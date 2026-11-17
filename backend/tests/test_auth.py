from __future__ import annotations

from app.core.ratelimit import SlidingWindowLimiter
from tests.conftest import PASSWORD, USERS


async def test_login_sets_httponly_cookie_and_returns_token(client):
    r = await client.post("/api/v1/auth/login", json={"email": USERS["engineer"], "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "engineer"
    assert "simulation:run" in body["user"]["permissions"]
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    me = await client.get("/api/v1/auth/me")  # cookie session
    assert me.status_code == 200 and me.json()["email"] == USERS["engineer"]


async def test_wrong_password_uses_error_envelope(client):
    r = await client.post("/api/v1/auth/login", json={"email": USERS["admin"], "password": "nope"})
    assert r.status_code == 401
    err = r.json()["error"]
    assert err["code"] == "unauthenticated" and err["request_id"]
    assert r.headers["x-request-id"] == err["request_id"]


async def test_protected_endpoints_require_auth(client):
    for path in ("/api/v1/branches", "/api/v1/incidents", "/api/v1/dashboard/overview", "/api/v1/audit"):
        assert (await client.get(path)).status_code == 401


async def test_cookie_mutations_require_csrf_header(client, core_server):
    await client.post("/api/v1/auth/login", json={"email": USERS["engineer"], "password": PASSWORD})
    payload = {"server_id": core_server.id, "scenario": "cpu_saturation"}
    r = await client.post("/api/v1/simulation/faults", json=payload)
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = await client.post("/api/v1/simulation/faults", json=payload, headers={"X-Requested-With": "urbanbank"})
    assert r.status_code == 201


async def test_rbac_observer_is_read_only(client, login, core_server):
    h = await login("observer")
    assert (await client.get("/api/v1/branches", headers=h)).status_code == 200
    r = await client.post("/api/v1/simulation/faults", headers=h,
                          json={"server_id": core_server.id, "scenario": "server_crash"})
    assert r.status_code == 403
    assert (await client.put("/api/v1/settings/monitoring.paused", headers=h, json={"value": True})).status_code == 403
    assert (await client.get("/api/v1/users", headers=h)).status_code == 403


async def test_responder_cannot_simulate_but_admin_manages_users(client, login):
    r = await client.post("/api/v1/simulation/faults", headers=await login("responder"),
                          json={"server_id": 1, "scenario": "server_crash"})
    assert r.status_code == 403
    admin = await login("admin")
    r = await client.post("/api/v1/users", headers=admin,
                          json={"email": "new@urbanbank.demo", "full_name": "New Person", "role": "observer",
                                "password": "a-long-enough-password"})
    assert r.status_code == 201
    dup = await client.post("/api/v1/users", headers=admin,
                            json={"email": "NEW@urbanbank.demo", "full_name": "Dup", "role": "observer",
                                  "password": "a-long-enough-password"})
    assert dup.status_code == 409
    me = (await client.get("/api/v1/auth/me", headers=admin)).json()
    self_demote = await client.patch(f"/api/v1/users/{me['id']}", headers=admin, json={"role": "observer"})
    assert self_demote.status_code == 409


async def test_tampered_token_rejected(client, login):
    h = await login("admin")
    token = h["Authorization"].split()[1]
    bad = {"Authorization": f"Bearer {token[:-2]}xx"}
    assert (await client.get("/api/v1/auth/me", headers=bad)).status_code == 401


def test_rate_limiter_window():
    limiter = SlidingWindowLimiter(limit=3, window_seconds=60)
    assert all(limiter.hit("k") for _ in range(3))
    assert not limiter.hit("k")
    assert limiter.hit("other")


async def test_login_rate_limited(client, monkeypatch):
    from app.modules.auth import router as auth_router

    monkeypatch.setattr(auth_router, "login_limiter", SlidingWindowLimiter(limit=2))
    for _ in range(2):
        await client.post("/api/v1/auth/login", json={"email": USERS["admin"], "password": "x"})
    r = await client.post("/api/v1/auth/login", json={"email": USERS["admin"], "password": PASSWORD})
    assert r.status_code == 429
