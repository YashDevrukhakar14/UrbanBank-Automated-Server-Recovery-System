"""Deterministic simulated monitoring agent.

A sample is a pure function of ``(server seed, tick, active fault)``. The same
inputs always produce the same numbers, which makes detection behaviour
reproducible in tests and demos. Replacing this module with a real agent only
requires producing the same ``Probe`` structure.
"""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass
from datetime import datetime

from app.models.enums import FaultScenario


@dataclass(frozen=True)
class Probe:
    heartbeat: bool
    health_check_ok: bool
    service_up: bool
    cpu_percent: float | None
    memory_percent: float | None
    disk_percent: float | None
    latency_ms: float | None
    packet_loss_percent: float | None

    @property
    def available(self) -> bool:
        return self.heartbeat and self.health_check_ok and self.service_up

    def as_dict(self) -> dict:
        data = asdict(self)
        data["available"] = self.available
        return data


@dataclass(frozen=True)
class ActiveFault:
    scenario: str
    severity: str


@dataclass(frozen=True)
class Baseline:
    cpu: float
    memory: float
    disk: float
    latency: float


# Overlay targets per severity. Chosen so that every severity crosses the
# "high" rule and only "critical" crosses the "critical" rule, with noise
# (±0.4) never flipping between the two.
_RESOURCE_LEVELS = {
    FaultScenario.cpu_saturation: {"low": 92.0, "medium": 94.0, "high": 95.5, "critical": 99.3},
    FaultScenario.memory_exhaustion: {"low": 93.5, "medium": 95.0, "high": 96.5, "critical": 99.2},
    FaultScenario.disk_critical: {"low": 91.0, "medium": 93.0, "high": 95.0, "critical": 98.6},
}
_PACKET_LOSS = {"low": 30.0, "medium": 55.0, "high": 80.0, "critical": 100.0}
_TIMEOUT_LATENCY = {"low": 1500.0, "medium": 2500.0, "high": 4000.0, "critical": 5000.0}


def baseline_for(seed: int) -> Baseline:
    rng = random.Random(seed)
    return Baseline(
        cpu=rng.uniform(18.0, 42.0),
        memory=rng.uniform(38.0, 62.0),
        disk=rng.uniform(42.0, 72.0),
        latency=rng.uniform(6.0, 28.0),
    )


def tick_for(at: datetime, interval_seconds: float) -> int:
    return int(at.timestamp() // interval_seconds)


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, value)), 2)


def generate(seed: int, tick: int, fault: ActiveFault | None = None) -> Probe:
    base = baseline_for(seed)
    rng = random.Random(f"{seed}:{tick}")
    drift = math.sin(tick / 45.0 + (seed % 17))

    cpu = base.cpu + 7.0 * drift + rng.gauss(0, 2.2)
    memory = base.memory + 3.0 * drift + rng.gauss(0, 0.8)
    disk = base.disk + rng.gauss(0, 0.15)
    latency = base.latency + 4.0 * drift + abs(rng.gauss(0, 2.5))
    loss = abs(rng.gauss(0, 0.15))
    heartbeat = health = service = True

    if fault is not None:
        scenario = FaultScenario(fault.scenario)
        noise = rng.uniform(-0.4, 0.4)
        if scenario in _RESOURCE_LEVELS:
            level = _RESOURCE_LEVELS[scenario][fault.severity] + noise
            if scenario is FaultScenario.cpu_saturation:
                cpu = level
                latency += 40.0 + 120.0 * (level - 90) / 10  # saturated hosts answer slower
            elif scenario is FaultScenario.memory_exhaustion:
                memory = level
            else:
                disk = level
        elif scenario is FaultScenario.network_failure:
            loss = _PACKET_LOSS[fault.severity]
            latency = 300.0 + 8.0 * loss + abs(noise) * 10
            health = loss < 50.0
        elif scenario is FaultScenario.health_check_timeout:
            latency = _TIMEOUT_LATENCY[fault.severity] + noise * 10
            health = False
        elif scenario is FaultScenario.service_unavailable:
            service = False
            health = False
        elif scenario is FaultScenario.server_crash:
            return Probe(False, False, False, None, None, None, None, None)

    return Probe(
        heartbeat=heartbeat,
        health_check_ok=health,
        service_up=service,
        cpu_percent=_clamp(cpu),
        memory_percent=_clamp(memory),
        disk_percent=_clamp(disk),
        latency_ms=round(max(1.0, latency), 1),
        packet_loss_percent=_clamp(loss),
    )
