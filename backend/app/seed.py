"""Idempotent, reproducible seed data.

* Reference data (alert rules, runbooks) is inserted when missing — safe to
  run on every deploy and never overwrites operator changes.
* Demo inventory, users and history are created only on an empty database.
  Historical incidents are flagged ``origin='seed'`` so analytics can label them.

Run with ``python -m app.seed``.
"""

from __future__ import annotations

import asyncio
import logging
import random
import secrets
import zlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import Role, hash_password
from app.db.session import dispose_engine, get_session_factory
from app.models import (
    AlertRule,
    AuditEvent,
    Branch,
    Incident,
    IncidentEvent,
    MetricHourly,
    MetricSample,
    RecoveryExecution,
    Runbook,
    Server,
    User,
)
from app.models.enums import IncidentCategory
from app.modules.monitoring.engine import hour_floor, rollup_row, sample_row, upsert_hourly
from app.modules.monitoring.generator import generate, tick_for
from app.modules.recovery.adapters import ACTIONS

logger = logging.getLogger("urbanbank.seed")

RULES = [
    ("cpu_high", "CPU utilisation high", "cpu_percent", ">=", 90, 2, "high", "cpu_saturation"),
    ("cpu_critical", "CPU saturated", "cpu_percent", ">=", 97, 2, "critical", "cpu_saturation"),
    ("memory_high", "Memory pressure", "memory_percent", ">=", 92, 2, "high", "memory_exhaustion"),
    ("memory_critical", "Memory near exhaustion", "memory_percent", ">=", 98, 2, "critical", "memory_exhaustion"),
    ("disk_high", "Disk usage high", "disk_percent", ">=", 90, 1, "high", "disk_space"),
    ("disk_critical", "Disk almost full", "disk_percent", ">=", 97, 1, "critical", "disk_space"),
    ("latency_high", "Network latency elevated", "latency_ms", ">=", 300, 3, "medium", "network_connectivity"),
    ("packet_loss_high", "Packet loss", "packet_loss_percent", ">=", 25, 2, "high", "network_connectivity"),
    ("packet_loss_critical", "Uplink unreachable", "packet_loss_percent", ">=", 90, 1, "critical",
     "network_connectivity"),
    ("service_down", "Primary service down", "service_up", "<=", 0, 1, "critical", "service_unavailable"),
    ("health_check_failed", "Health check failing", "health_check_ok", "<=", 0, 2, "high", "health_check_timeout"),
    ("heartbeat_lost", "Heartbeat lost", "heartbeat", "<=", 0, 1, "critical", "server_crash"),
]

RUNBOOKS = [
    {"key": "restart-service", "name": "Restart application service",
     "description": "Confirms the host is reachable, restarts the primary service and re-runs the health check.",
     "categories": ["service_unavailable", "cpu_saturation", "memory_exhaustion", "health_check_timeout"],
     "steps": ["check_connectivity", "restart_service", "retry_health_check"], "max_attempts": 3,
     "min_role": Role.responder.value},
    {"key": "power-cycle", "name": "Power-cycle server (out-of-band)",
     "description": "Uses the BMC to power-cycle an unresponsive host. Requires an engineer.",
     "categories": ["server_crash"], "steps": ["check_connectivity", "reboot_server", "retry_health_check"],
     "max_attempts": 2, "min_role": Role.engineer.value},
    {"key": "disk-cleanup", "name": "Reclaim disk space",
     "description": "Validates usage, rotates logs and purges caches, then validates again.",
     "categories": ["disk_space"], "steps": ["validate_disk", "clear_disk_space", "validate_disk"],
     "max_attempts": 2, "min_role": Role.responder.value},
    {"key": "network-reset", "name": "Reset network uplink",
     "description": "Checks reachability, resets the NIC and renews the uplink route.",
     "categories": ["network_connectivity"], "steps": ["check_connectivity", "reset_network_interface",
                                                       "check_connectivity"],
     "max_attempts": 3, "min_role": Role.responder.value},
    {"key": "health-recheck", "name": "Retry health check only",
     "description": "Non-invasive: re-probes the health endpoint. Resolves only transient failures.",
     "categories": ["health_check_timeout"], "steps": ["retry_health_check"], "max_attempts": 2,
     "min_role": Role.responder.value},
]

BRANCHES = [
    ("MUM-DC1", "Mumbai Head Office Data Centre", "Mumbai", "Maharashtra", "West", "datacenter", 19.07, 72.88),
    ("MUM-AND", "Andheri East", "Mumbai", "Maharashtra", "West", "hub", 19.12, 72.85),
    ("PUN-SHV", "Shivajinagar", "Pune", "Maharashtra", "West", "branch", 18.53, 73.85),
    ("AMD-NAV", "Navrangpura", "Ahmedabad", "Gujarat", "West", "branch", 23.04, 72.56),
    ("SUR-ADJ", "Adajan", "Surat", "Gujarat", "West", "branch", 21.20, 72.79),
    ("DEL-CNP", "Connaught Place", "New Delhi", "Delhi", "North", "hub", 28.63, 77.22),
    ("PNP-MDT", "Model Town", "Panipat", "Haryana", "North", "branch", 29.39, 76.97),
    ("HYD-GCB", "Gachibowli", "Hyderabad", "Telangana", "South", "hub", 17.44, 78.35),
    ("BLR-KRM", "Koramangala", "Bengaluru", "Karnataka", "South", "branch", 12.93, 77.62),
    ("CHE-TNG", "T. Nagar", "Chennai", "Tamil Nadu", "South", "branch", 13.04, 80.23),
    ("NAG-DHP", "Dharampeth", "Nagpur", "Maharashtra", "Central", "branch", 21.14, 79.07),
    ("KOL-PKS", "Park Street", "Kolkata", "West Bengal", "East", "branch", 22.55, 88.35),
]

ROLE_TEMPLATES = {
    "core": ("core-banking", "RHEL 9.4", [{"name": "core-banking-api", "port": 8443, "critical": True},
                                          {"name": "node-exporter", "port": 9100, "critical": False}]),
    "db": ("database", "RHEL 9.4", [{"name": "postgresql", "port": 5432, "critical": True},
                                    {"name": "pgbouncer", "port": 6432, "critical": False}]),
    "atm": ("atm-gateway", "Ubuntu 22.04 LTS", [{"name": "atm-switch", "port": 7001, "critical": True},
                                               {"name": "iso8583-listener", "port": 7002, "critical": False}]),
    "edge": ("network-edge", "VyOS 1.4", [{"name": "ipsec-gateway", "port": 4500, "critical": True},
                                         {"name": "bgp", "port": 179, "critical": False}]),
    "pay": ("payments-switch", "RHEL 9.4", [{"name": "upi-imps-switch", "port": 9443, "critical": True}]),
    "auth": ("identity", "Ubuntu 22.04 LTS", [{"name": "auth-service", "port": 8080, "critical": True}]),
}
DC_LAYOUT = ["core", "core", "db", "db", "pay", "auth", "edge"]
HUB_LAYOUT = ["core", "db", "atm", "atm", "edge"]
BRANCH_LAYOUT = ["core", "db", "atm", "edge"]

DEMO_USERS = [
    ("admin@urbanbank.demo", "Priya Raman", Role.admin),
    ("engineer@urbanbank.demo", "Arjun Mehta", Role.engineer),
    ("responder@urbanbank.demo", "Neha Kulkarni", Role.responder),
    ("observer@urbanbank.demo", "Rahul Iyer", Role.observer),
]

CATEGORY_RUNBOOK = {
    "server_crash": "power-cycle", "service_unavailable": "restart-service", "cpu_saturation": "restart-service",
    "memory_exhaustion": "restart-service", "health_check_timeout": "restart-service",
    "disk_space": "disk-cleanup", "network_connectivity": "network-reset",
}
UNAVAILABLE = {"server_crash", "service_unavailable", "network_connectivity"}


async def seed_reference(session: AsyncSession) -> None:
    existing_rules = set((await session.execute(select(AlertRule.key))).scalars())
    for key, name, metric, op, threshold, consecutive, severity, category in RULES:
        if key not in existing_rules:
            session.add(AlertRule(
                key=key, name=name, metric=metric, operator=op, threshold=threshold,
                consecutive_samples=consecutive, severity=severity, category=category,
                description=f"Fires when {metric} {op} {threshold:g} for {consecutive} consecutive sample(s).",
            ))
    existing_runbooks = set((await session.execute(select(Runbook.key))).scalars())
    for rb in RUNBOOKS:
        if rb["key"] not in existing_runbooks:
            session.add(Runbook(
                key=rb["key"], name=rb["name"], description=rb["description"], categories=rb["categories"],
                steps=[{"action": a, "label": ACTIONS[a].label} for a in rb["steps"]],
                max_attempts=rb["max_attempts"], min_role=rb["min_role"], step_timeout_seconds=30.0,
            ))
    await session.flush()


async def seed_users(session: AsyncSession) -> str | None:
    if (await session.execute(select(func.count(User.id)))).scalar_one():
        return None
    settings = get_settings()
    password = settings.demo_user_password
    generated = None
    if not password:
        password = generated = secrets.token_urlsafe(12)
    hashed = hash_password(password)
    for email, name, role in DEMO_USERS:
        session.add(User(email=email, full_name=name, role=role.value, password_hash=hashed))
    await session.flush()
    return generated


async def seed_inventory(session: AsyncSession) -> list[Server]:
    servers: list[Server] = []
    now = datetime.now(UTC)
    rng = random.Random(2024)
    for b_index, (code, name, city, state, region, tier, lat, lon) in enumerate(BRANCHES, start=1):
        branch = Branch(code=code, name=name, city=city, state=state, region=region, tier=tier,
                        latitude=lat, longitude=lon, created_at=now - timedelta(days=120))
        session.add(branch)
        await session.flush()
        layout = DC_LAYOUT if tier == "datacenter" else HUB_LAYOUT if tier == "hub" else BRANCH_LAYOUT
        counters: dict[str, int] = {}
        for s_index, role_key in enumerate(layout, start=1):
            counters[role_key] = counters.get(role_key, 0) + 1
            role, os_name, services = ROLE_TEMPLATES[role_key]
            hostname = f"{code.lower()}-{role_key}-{counters[role_key]:02d}"
            server = Server(
                branch_id=branch.id, hostname=hostname, role=role, ip_address=f"10.{20 + b_index}.{s_index}.10",
                os=os_name, agent_type="simulated", services=services, seed=_server_seed(hostname),
                status="healthy", booted_at=now - timedelta(days=rng.randint(3, 60), hours=rng.randint(0, 23)),
                created_at=now - timedelta(days=120),
            )
            session.add(server)
            servers.append(server)
    await session.flush()
    return servers


def _server_seed(hostname: str) -> int:
    """Keep deterministic CRC32 seeds within PostgreSQL's signed INTEGER range."""
    return zlib.crc32(hostname.encode()) & 0x7FFFFFFF


async def seed_history(session: AsyncSession, servers: list[Server], days: int) -> int:
    """Hourly rollups + resolved incidents for the past ``days``, deterministic (seed 7)."""
    if days <= 0:
        return 0
    settings = get_settings()
    rng = random.Random(7)
    now = datetime.now(UTC)
    current_hour = hour_floor(now - timedelta(minutes=16))  # later hours come from recent raw samples
    samples_per_hour = int(3600 / settings.monitor_interval_seconds)
    users = {u.role: u for u in (await session.execute(select(User))).scalars()}
    runbooks = {r.key: r for r in (await session.execute(select(Runbook))).scalars()}
    categories = [c.value for c in IncidentCategory]

    # Plan incidents first so availability rollups reflect them.
    downtime: dict[tuple[int, datetime], int] = {}
    planned = []
    start = now - timedelta(days=days)
    t = start + timedelta(hours=rng.uniform(2, 10))
    while t < now - timedelta(hours=2):
        server = rng.choice(servers)
        category = rng.choices(categories, weights=[1, 2, 2, 2, 2, 2, 3])[0]
        severity = "critical" if category in UNAVAILABLE or rng.random() < 0.3 else "high"
        detect = rng.uniform(6, 45)
        outcome = rng.choices(["auto", "retry", "manual"], weights=[6, 2, 2])[0]
        repair = rng.uniform(90, 1800) if outcome != "manual" else rng.uniform(900, 5400)
        planned.append((server, category, severity, t, detect, repair, outcome))
        if category in UNAVAILABLE:
            down_seconds = detect + repair
            hour = hour_floor(t)
            remaining = down_seconds
            cursor = t
            while remaining > 0:
                hour = hour_floor(cursor)
                in_hour = min(remaining, (hour + timedelta(hours=1) - cursor).total_seconds())
                key = (server.id, hour)
                downtime[key] = downtime.get(key, 0) + int(in_hour / settings.monitor_interval_seconds)
                remaining -= in_hour
                cursor = hour + timedelta(hours=1)
        t += timedelta(hours=rng.uniform(5, 16))

    # Hourly rollups for complete past hours (current hour is filled by raw samples).
    from app.modules.monitoring.generator import baseline_for

    rows = []
    hour = hour_floor(start)
    while hour < current_hour:
        for server in servers:
            base = baseline_for(server.seed)
            down = min(samples_per_hour, downtime.get((server.id, hour), 0))
            data = samples_per_hour - (down if server.role != "network-edge" else 0)
            cpu = base.cpu + rng.uniform(-3, 3)
            mem = base.memory + rng.uniform(-1, 1)
            lat = base.latency + rng.uniform(-2, 2)
            rows.append({
                "server_id": server.id, "hour": hour, "samples": samples_per_hour,
                "available_samples": samples_per_hour - down, "data_samples": data,
                "cpu_sum": cpu * data, "cpu_max": min(100.0, cpu + 9), "memory_sum": mem * data,
                "memory_max": min(100.0, mem + 3), "disk_max": base.disk + 0.4, "latency_sum": lat * data,
            })
        hour += timedelta(hours=1)
        if len(rows) >= 5000:
            await session.execute(insert(MetricHourly), rows)
            rows = []
    if rows:
        await session.execute(insert(MetricHourly), rows)

    responder = users.get(Role.responder.value)
    engineer = users.get(Role.engineer.value)
    for server, category, severity, onset, detect, repair, outcome in planned:
        detected = onset + timedelta(seconds=detect)
        resolved = detected + timedelta(seconds=repair)
        acknowledged = detected + timedelta(seconds=rng.uniform(20, 240))
        if acknowledged > resolved:
            acknowledged = detected + (resolved - detected) / 3
        runbook = runbooks[CATEGORY_RUNBOOK[category]]
        actor = engineer if runbook.min_role == Role.engineer.value else responder
        from app.modules.incidents.service import CATEGORY_TITLES

        incident = Incident(
            server_id=server.id, category=category, severity=severity, status="closed",
            title=f"{CATEGORY_TITLES[IncidentCategory(category)]} on {server.hostname}",
            description="Historical demonstration incident (seed data).", trigger_snapshot={"seeded": True},
            onset_at=onset, detected_at=detected, acknowledged_at=acknowledged, resolved_at=resolved,
            closed_at=resolved + timedelta(minutes=rng.uniform(5, 90)), assignee_id=actor.id if actor else None,
            resolved_by_recovery=outcome != "manual", origin="seed", updated_at=resolved,
            resolution_summary=("Resolved by verified runbook execution (seed data)." if outcome != "manual"
                                else "Vendor engineer replaced faulty component on site (seed data)."),
        )
        session.add(incident)
        await session.flush()
        events = [
            ("detected", f"Detected by monitoring. Time to detect {detect:.0f}s.", None, detected),
            ("status_changed", "Status changed from detected to acknowledged", actor, acknowledged),
        ]
        attempts = 1 if outcome == "auto" else 2
        cursor = acknowledged + timedelta(seconds=30)
        for attempt in range(1, attempts + 1):
            ok = outcome == "auto" or (outcome == "retry" and attempt == 2)
            finish = cursor + timedelta(seconds=rng.uniform(8, 25))
            if outcome == "manual" or ok:
                finish = min(finish, resolved)
            session.add(RecoveryExecution(
                incident_id=incident.id, runbook_id=runbook.id, server_id=server.id,
                status="succeeded" if ok else "failed", attempt=attempt,
                trigger="manual" if attempt == 1 else "retry", triggered_by_id=actor.id if actor else None,
                queued_at=cursor, started_at=cursor, finished_at=finish,
                step_results=[{"index": i + 1, "action": s["action"], "label": s["label"], "ok": True,
                               "detail": "completed (seed)"} for i, s in enumerate(runbook.steps)],
                verification={"passed": ok, "seeded": True},
                error=None if ok else "verification failed (seed)",
            ))
            events.append(("recovery_started", f"Runbook '{runbook.name}' started (attempt {attempt})", None, cursor))
            events.append(("recovery_succeeded" if ok else "recovery_failed",
                           "Verified healthy (seed)" if ok else "Verification failed (seed)", None, finish))
            cursor = finish + timedelta(seconds=20)
        if outcome == "manual":
            events.append(("escalated", "Automated recovery failed. Manual intervention required.", None, cursor))
        events.append(("status_changed", "Status changed to resolved", actor if outcome == "manual" else None,
                       resolved))
        events.append(("status_changed", "Status changed from resolved to closed", actor, incident.closed_at))
        for kind, message, who, at in events:
            session.add(IncidentEvent(incident_id=incident.id, kind=kind, message=message,
                                      actor_id=who.id if who else None, created_at=at, data={"seeded": True}))
    return len(planned)


async def seed_recent_samples(session: AsyncSession, servers: list[Server], minutes: int = 15) -> None:
    settings = get_settings()
    interval = settings.monitor_interval_seconds
    now = datetime.now(UTC)
    start_tick = tick_for(now - timedelta(minutes=minutes), interval)
    end_tick = tick_for(now, interval)
    samples, rollups = [], {}
    for server in servers:
        for tick in range(start_tick, end_tick):
            at = datetime.fromtimestamp(tick * interval, UTC)
            probe = generate(server.seed, tick)
            samples.append(sample_row(server.id, at, probe))
            row = rollup_row(server.id, at, probe)
            key = (server.id, row["hour"])
            if key in rollups:
                agg = rollups[key]
                for field in ("samples", "available_samples", "data_samples", "cpu_sum", "memory_sum",
                              "latency_sum"):
                    agg[field] += row[field]
                for field in ("cpu_max", "memory_max", "disk_max"):
                    agg[field] = max(agg[field], row[field])
            else:
                rollups[key] = row
        server.last_heartbeat_at = server.last_health_check_at = now
    for i in range(0, len(samples), 5000):
        await session.execute(insert(MetricSample), samples[i:i + 5000])
    await upsert_hourly(session, list(rollups.values()))


async def run_seed() -> None:
    settings = get_settings()
    async with get_session_factory()() as session:
        await seed_reference(session)
        generated_password = await seed_users(session)
        has_inventory = (await session.execute(select(func.count(Branch.id)))).scalar_one() > 0
        if not has_inventory:
            servers = await seed_inventory(session)
            count = await seed_history(session, servers, settings.seed_history_days)
            await seed_recent_samples(session, servers)
            session.add(AuditEvent(action="system.seeded", entity_type="system", entity_id=None,
                                   summary=f"Seeded {len(BRANCHES)} branches, {len(servers)} servers, "
                                           f"{count} historical incidents"))
            logger.info("Seeded %s branches, %s servers, %s historical incidents", len(BRANCHES), len(servers), count)
        else:
            logger.info("Inventory present; reference data checked")
        await session.commit()
    if generated_password:
        # Never print generated passwords to logs or stdout.
        logger.warning(
            "Demo users were created with a random password because DEMO_USER_PASSWORD was unset. "
            "Set DEMO_USER_PASSWORD before seeding to sign in with a known local password."
        )


async def _main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    try:
        await run_seed()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(_main())
