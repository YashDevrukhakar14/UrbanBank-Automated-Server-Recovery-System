"""Recovery adapters: the only code allowed to act on infrastructure.

* ``SimulationAdapter`` acts on simulated servers by changing fault-injection
  state. It never touches the host.
* ``AllowlistedHttpAdapter`` forwards *allowlisted* action names to an
  operator-provided agent endpoint. Disabled unless explicitly configured.

No adapter runs shell commands.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import FaultInjection, Server
from app.models.enums import FaultScenario, FaultStatus, RecoveryBehavior
from app.modules.monitoring.generator import ActiveFault, Probe, generate, tick_for


@dataclass(frozen=True)
class ActionSpec:
    key: str
    label: str
    kind: str  # "diagnostic" | "remediation"
    simulated_seconds: float
    clears: frozenset[str] = frozenset()


F = FaultScenario
ACTIONS: dict[str, ActionSpec] = {
    a.key: a
    for a in [
        ActionSpec("check_connectivity", "Check network reachability", "diagnostic", 1.0),
        ActionSpec("validate_disk", "Validate disk usage and inode headroom", "diagnostic", 1.0),
        ActionSpec("retry_health_check", "Retry application health check", "diagnostic", 1.5),
        ActionSpec("restart_service", "Restart primary application service", "remediation", 3.0,
                   frozenset({F.service_unavailable, F.cpu_saturation, F.memory_exhaustion, F.health_check_timeout})),
        ActionSpec("reboot_server", "Power-cycle server via out-of-band management", "remediation", 6.0,
                   frozenset({F.server_crash, F.service_unavailable, F.cpu_saturation, F.memory_exhaustion,
                              F.health_check_timeout})),
        ActionSpec("clear_disk_space", "Rotate logs and purge temp/cache volumes", "remediation", 3.0,
                   frozenset({F.disk_critical})),
        ActionSpec("reset_network_interface", "Reset NIC and renew uplink route", "remediation", 2.0,
                   frozenset({F.network_failure})),
    ]
}


@dataclass
class StepContext:
    time_scale: float
    timeout_seconds: float
    execution_id: int


@dataclass
class StepOutcome:
    ok: bool
    detail: str
    observations: dict = field(default_factory=dict)


class RecoveryAdapter(Protocol):
    name: str

    async def execute(self, session: AsyncSession, server: Server, action: str, ctx: StepContext) -> StepOutcome: ...

    async def probe(self, session: AsyncSession, server: Server, at: datetime) -> Probe: ...


class SimulationAdapter:
    name = "simulation"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def _active_fault(self, session: AsyncSession, server: Server) -> FaultInjection | None:
        return (await session.execute(
            select(FaultInjection).where(FaultInjection.server_id == server.id,
                                         FaultInjection.status == FaultStatus.active.value)
        )).scalar_one_or_none()

    async def probe(self, session: AsyncSession, server: Server, at: datetime) -> Probe:
        fault = await self._active_fault(session, server)
        tick = tick_for(at, self.settings.monitor_interval_seconds)
        return generate(server.seed, tick, ActiveFault(fault.scenario, fault.severity) if fault else None)

    async def execute(self, session: AsyncSession, server: Server, action: str, ctx: StepContext) -> StepOutcome:
        spec = ACTIONS[action]
        fault = await self._active_fault(session, server)
        behavior = fault.recovery_behavior if fault else RecoveryBehavior.recoverable.value

        if spec.kind == "remediation" and behavior == RecoveryBehavior.timeout.value:
            # The simulated agent never answers; the engine's timeout fires.
            await asyncio.sleep(ctx.timeout_seconds + 0.25)
        await asyncio.sleep(spec.simulated_seconds * ctx.time_scale)

        now = datetime.now(UTC)
        if spec.kind == "diagnostic":
            probe = await self.probe(session, server, now)
            return StepOutcome(True, _summarise(action, probe), {"probe": probe.as_dict()})

        if fault is None:
            return StepOutcome(True, "completed (no active fault on simulated agent)")
        if fault.scenario not in spec.clears:
            return StepOutcome(True, f"completed, but this action does not address "
                                     f"'{fault.scenario.replace('_', ' ')}'")
        if behavior == RecoveryBehavior.unrecoverable.value:
            return StepOutcome(True, "command acknowledged by agent")
        fault.status = FaultStatus.cleared.value
        fault.cleared_at = now
        fault.cleared_by = f"recovery:{ctx.execution_id}"
        await session.flush()
        return StepOutcome(True, "completed")


def _summarise(action: str, probe: Probe) -> str:
    if not probe.heartbeat:
        return "No response from host (heartbeat missing)"
    if action == "check_connectivity":
        return f"Reachable - latency {probe.latency_ms:g} ms, packet loss {probe.packet_loss_percent:g}%"
    if action == "validate_disk":
        return f"Disk usage {probe.disk_percent:g}%"
    state = "passing" if probe.health_check_ok else "failing"
    return f"Health check {state}; service {'up' if probe.service_up else 'down'}"


class AllowlistedHttpAdapter:
    """Calls ``POST {base}/agents/{hostname}/actions/{action}`` for allowlisted actions only."""

    name = "allowlisted_http"

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        if not settings.recovery_http_base_url:
            raise ValueError("RECOVERY_HTTP_BASE_URL is required for the allowlisted_http adapter")
        self.allowlist = settings.http_allowlist
        self.client = httpx.AsyncClient(base_url=settings.recovery_http_base_url, timeout=10.0, transport=transport)

    async def execute(self, session: AsyncSession, server: Server, action: str, ctx: StepContext) -> StepOutcome:
        if action not in self.allowlist:
            return StepOutcome(False, f"Action '{action}' is not allowlisted for real infrastructure")
        response = await self.client.post(f"/agents/{server.hostname}/actions/{action}",
                                          json={"execution_id": ctx.execution_id})
        return StepOutcome(response.is_success, f"Agent responded HTTP {response.status_code}")

    async def probe(self, session: AsyncSession, server: Server, at: datetime) -> Probe:
        response = await self.client.get(f"/agents/{server.hostname}/probe")
        response.raise_for_status()
        data = response.json()
        return Probe(**{k: data.get(k) for k in Probe.__dataclass_fields__})


def adapter_for(server: Server, settings: Settings, cache: dict[str, RecoveryAdapter]) -> RecoveryAdapter | None:
    if server.agent_type == "simulated":
        key = "simulation"
        factory = SimulationAdapter
    elif settings.recovery_adapter == "allowlisted_http":
        key = "allowlisted_http"
        factory = AllowlistedHttpAdapter
    else:
        return None
    if key not in cache:
        cache[key] = factory(settings)
    return cache[key]
