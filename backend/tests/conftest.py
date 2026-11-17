from __future__ import annotations

import os

# Configure the environment before the app (and its cached settings) is imported.
os.environ.update({
    "APP_ENV": "test",
    "LOG_JSON": "false",
    "LOG_LEVEL": "WARNING",
    "SIM_TIME_SCALE": "0",
    "MONITOR_INTERVAL_SECONDS": "5",
    "DEMO_USER_PASSWORD": "correct-horse-battery",
    "SEED_HISTORY_DAYS": "0",
    "LOGIN_RATE_LIMIT_PER_MINUTE": "1000",
    "BCRYPT_ROUNDS": "4",
})

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import build_engine, dispose_engine, get_session_factory, set_engine
from app.main import app
from app.models import Server
from app.modules.auth.router import login_limiter
from app.modules.monitoring.engine import MonitoringEngine
from app.modules.recovery.engine import RecoveryEngine
from app.seed import seed_inventory, seed_reference, seed_users

PASSWORD = "correct-horse-battery"
USERS = {
    "admin": "admin@urbanbank.demo",
    "engineer": "engineer@urbanbank.demo",
    "responder": "responder@urbanbank.demo",
    "observer": "observer@urbanbank.demo",
}


@pytest.fixture
async def db_engine(tmp_path):
    engine = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    set_engine(engine)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with get_session_factory()() as session:
        await seed_reference(session)
        await seed_users(session)
        await seed_inventory(session)
        await session.commit()
    login_limiter.reset()
    yield engine
    await dispose_engine()


@pytest.fixture
def session_factory(db_engine):
    return get_session_factory()


@pytest.fixture
async def session(session_factory):
    async with session_factory() as s:
        yield s


@pytest.fixture
async def client(db_engine):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


async def _token(client: httpx.AsyncClient, role: str) -> dict[str, str]:
    r = await client.post("/api/v1/auth/login", json={"email": USERS[role], "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.cookies.clear()  # use bearer auth explicitly in tests
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def login(client):
    cache: dict[str, dict[str, str]] = {}

    async def _login(role: str = "admin") -> dict[str, str]:
        if role not in cache:
            cache[role] = await _token(client, role)
        return cache[role]

    return _login


class Clock:
    """Deterministic monitoring clock aligned to the 5 s interval."""

    def __init__(self) -> None:
        # Start in the recent past so cycle timestamps never run ahead of wall-clock
        # time used by API calls (resolve, recovery queueing).
        now = datetime.now(UTC) - timedelta(minutes=3)
        self.t = now.replace(second=(now.second // 5) * 5, microsecond=0)

    def tick(self) -> datetime:
        self.t += timedelta(seconds=5)
        return self.t


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def monitor(session_factory) -> MonitoringEngine:
    return MonitoringEngine(session_factory, get_settings())


@pytest.fixture
def recovery(session_factory, monitor) -> RecoveryEngine:
    return RecoveryEngine(session_factory, get_settings(), monitor)


@pytest.fixture
async def core_server(session) -> Server:
    return (await session.execute(select(Server).where(Server.hostname == "pun-shv-core-01"))).scalar_one()


@pytest.fixture
def cycles(monitor, clock):
    async def _run(n: int = 1):
        reports = []
        for _ in range(n):
            reports.append(await monitor.run_cycle(clock.tick()))
        return reports

    return _run
