"""Unit tests for the deterministic agent and rule evaluation (no database)."""

from __future__ import annotations

import pytest

from app.models.enums import FaultScenario, FaultSeverity
from app.modules.monitoring.engine import derive_server_status
from app.modules.monitoring.generator import ActiveFault, generate
from app.modules.monitoring.rules import RuleSpec, breaches, is_firing
from app.seed import RULES

SPECS = [RuleSpec(i, k, n, m, op, float(t), c, s, cat) for i, (k, n, m, op, t, c, s, cat) in enumerate(RULES, 1)]


def breached(probe):
    return {r.key for r in SPECS if breaches(r, probe)}


def test_generation_is_deterministic():
    fault = ActiveFault("cpu_saturation", "high")
    assert generate(12345, 9001) == generate(12345, 9001)
    assert generate(12345, 9001, fault) == generate(12345, 9001, fault)
    assert generate(12345, 9001) != generate(12345, 9002)


@pytest.mark.parametrize("seed", [1, 77, 2024, 99_999, 3_141_592])
def test_healthy_baseline_never_breaches_any_rule(seed):
    for tick in range(0, 5000, 7):
        probe = generate(seed, tick)
        assert probe.available
        assert breached(probe) == set(), f"false positive at tick {tick}: {breached(probe)}"


EXPECTED = {
    # scenario: (rule fired at low..high severity, extra rule only at critical)
    FaultScenario.cpu_saturation: ("cpu_high", "cpu_critical"),
    FaultScenario.memory_exhaustion: ("memory_high", "memory_critical"),
    FaultScenario.disk_critical: ("disk_high", "disk_critical"),
}


@pytest.mark.parametrize("scenario", list(EXPECTED))
@pytest.mark.parametrize("severity", list(FaultSeverity))
def test_resource_faults_cross_expected_thresholds(scenario, severity):
    high_rule, critical_rule = EXPECTED[scenario]
    for tick in range(200):
        keys = breached(generate(4242, tick, ActiveFault(scenario.value, severity.value)))
        assert high_rule in keys
        assert (critical_rule in keys) == (severity is FaultSeverity.critical)


def test_crash_produces_no_data_and_lost_heartbeat():
    probe = generate(1, 1, ActiveFault("server_crash", "critical"))
    assert not probe.heartbeat and probe.cpu_percent is None
    assert {"heartbeat_lost", "service_down", "health_check_failed"} <= breached(probe)


def test_network_failure_severity_controls_health_check():
    low = generate(5, 5, ActiveFault("network_failure", "low"))
    critical = generate(5, 5, ActiveFault("network_failure", "critical"))
    assert low.health_check_ok and "packet_loss_high" in breached(low)
    assert not critical.health_check_ok and "packet_loss_critical" in breached(critical)


def test_consecutive_samples_required():
    rule = next(r for r in SPECS if r.key == "cpu_high")
    hot = generate(3, 3, ActiveFault("cpu_saturation", "high"))
    cool = generate(3, 3)
    assert not is_firing(rule, [cool, hot])
    assert is_firing(rule, [cool, hot, hot])
    assert not is_firing(rule, [hot, hot, cool])


def test_server_status_derivation():
    assert derive_server_status([]) == "healthy"
    assert derive_server_status([("high", "cpu_saturation")]) == "degraded"
    assert derive_server_status([("critical", "disk_space")]) == "degraded"
    assert derive_server_status([("critical", "server_crash"), ("high", "health_check_timeout")]) == "unavailable"
    assert derive_server_status([("low", "cpu_saturation")]) == "healthy"
