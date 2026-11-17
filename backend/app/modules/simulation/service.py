"""Failure simulation: inject and clear faults on simulated servers only."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Branch, FaultInjection, Incident, Server, User
from app.models.enums import FaultScenario, FaultStatus, IncidentCategory
from app.modules.audit import service as audit

SCENARIOS: list[dict] = [
    {"key": FaultScenario.server_crash, "name": "Server crash",
     "description": "Host stops responding: no heartbeat, no metrics, all services down.",
     "expected_category": IncidentCategory.server_crash, "severity_sensitive": False,
     "signals": ["heartbeat", "service_up", "health_check_ok"]},
    {"key": FaultScenario.cpu_saturation, "name": "CPU saturation",
     "description": "A runaway process pins the CPU; latency rises.",
     "expected_category": IncidentCategory.cpu_saturation, "severity_sensitive": True,
     "signals": ["cpu_percent", "latency_ms"]},
    {"key": FaultScenario.memory_exhaustion, "name": "Memory exhaustion",
     "description": "Resident memory climbs towards the OOM threshold.",
     "expected_category": IncidentCategory.memory_exhaustion, "severity_sensitive": True,
     "signals": ["memory_percent"]},
    {"key": FaultScenario.disk_critical, "name": "Disk space critical",
     "description": "Log and journal growth fills the data volume.",
     "expected_category": IncidentCategory.disk_space, "severity_sensitive": True,
     "signals": ["disk_percent"]},
    {"key": FaultScenario.network_failure, "name": "Network connectivity failure",
     "description": "Uplink drops packets; health checks fail above 50% loss.",
     "expected_category": IncidentCategory.network_connectivity, "severity_sensitive": True,
     "signals": ["packet_loss_percent", "latency_ms", "health_check_ok"]},
    {"key": FaultScenario.service_unavailable, "name": "Application service unavailable",
     "description": "The primary service process exits; host stays up.",
     "expected_category": IncidentCategory.service_unavailable, "severity_sensitive": False,
     "signals": ["service_up", "health_check_ok"]},
    {"key": FaultScenario.health_check_timeout, "name": "Health-check timeout",
     "description": "Service is up but its health endpoint does not answer in time.",
     "expected_category": IncidentCategory.health_check_timeout, "severity_sensitive": True,
     "signals": ["health_check_ok", "latency_ms"]},
]


async def inject(
    session: AsyncSession, *, server_id: int, scenario: str, severity: str, recovery_behavior: str,
    note: str | None, actor: User, request=None,
) -> FaultInjection:
    server = await session.get(Server, server_id)
    if server is None:
        raise NotFoundError("Server not found")
    if server.agent_type != "simulated":
        raise AppError("Faults can only be injected into simulated servers", code="not_simulated")
    existing = (await session.execute(
        select(FaultInjection.id).where(FaultInjection.server_id == server_id,
                                        FaultInjection.status == FaultStatus.active.value)
    )).first()
    if existing:
        raise ConflictError("This server already has an active simulated fault. Clear it first.")
    fault = FaultInjection(
        server_id=server_id, scenario=scenario, severity=severity, recovery_behavior=recovery_behavior,
        note=note, status=FaultStatus.active.value, started_at=datetime.now(UTC), created_by_id=actor.id,
    )
    session.add(fault)
    await session.flush()
    audit.record(session, action="simulation.fault_injected", entity_type="server", entity_id=server.id,
                 summary=f"Simulated {scenario.replace('_', ' ')} ({severity}) on {server.hostname}",
                 actor=actor, detail={"fault_id": fault.id, "recovery_behavior": recovery_behavior},
                 request=request)
    return fault


async def clear(session: AsyncSession, fault: FaultInjection, actor: User, request=None) -> None:
    if fault.status != FaultStatus.active.value:
        raise ConflictError("Fault is already cleared")
    fault.status = FaultStatus.cleared.value
    fault.cleared_at = datetime.now(UTC)
    fault.cleared_by = f"manual:{actor.email}"
    server = await session.get(Server, fault.server_id)
    audit.record(session, action="simulation.fault_cleared", entity_type="server", entity_id=fault.server_id,
                 summary=f"Cleared simulated {fault.scenario.replace('_', ' ')} on {server.hostname}",
                 actor=actor, detail={"fault_id": fault.id}, request=request)


def list_query(*, status: str | None = None) -> Select:
    latest_incident = (
        select(func.max(Incident.id)).where(Incident.fault_injection_id == FaultInjection.id)
        .correlate(FaultInjection).scalar_subquery()
    )
    stmt = (
        select(FaultInjection, Server.hostname, Branch.code, latest_incident.label("incident_id"))
        .join(Server, Server.id == FaultInjection.server_id)
        .join(Branch, Branch.id == Server.branch_id)
        .order_by(FaultInjection.started_at.desc(), FaultInjection.id.desc())
    )
    if status:
        stmt = stmt.where(FaultInjection.status == status)
    return stmt
