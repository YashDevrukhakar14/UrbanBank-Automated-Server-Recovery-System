"""Alert rule evaluation (pure functions, no I/O)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.modules.monitoring.generator import Probe

# Metrics a rule may reference, with human units for messages.
RULE_METRICS: dict[str, str] = {
    "cpu_percent": "%",
    "memory_percent": "%",
    "disk_percent": "%",
    "latency_ms": " ms",
    "packet_loss_percent": "%",
    "heartbeat": "",
    "health_check_ok": "",
    "service_up": "",
}

BOOLEAN_METRICS = {"heartbeat", "health_check_ok", "service_up"}


@dataclass(frozen=True)
class RuleSpec:
    id: int
    key: str
    name: str
    metric: str
    operator: str
    threshold: float
    consecutive_samples: int
    severity: str
    category: str


def metric_value(probe: Probe, metric: str) -> float | None:
    value = getattr(probe, metric)
    if value is None:
        return None
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    return float(value)


def breaches(rule: RuleSpec, probe: Probe) -> bool:
    value = metric_value(probe, rule.metric)
    if value is None:
        # Missing data never satisfies a threshold; the heartbeat rule covers it.
        return False
    return value >= rule.threshold if rule.operator == ">=" else value <= rule.threshold


def is_firing(rule: RuleSpec, history: Sequence[Probe]) -> bool:
    """True if the most recent ``consecutive_samples`` probes all breach."""
    needed = rule.consecutive_samples
    if len(history) < needed:
        return False
    return all(breaches(rule, p) for p in history[-needed:])


def describe(rule: RuleSpec, probe: Probe, hostname: str) -> str:
    if rule.metric in BOOLEAN_METRICS:
        return f"{rule.name} on {hostname}"
    value = metric_value(probe, rule.metric)
    unit = RULE_METRICS.get(rule.metric, "")
    return f"{rule.name} on {hostname}: {value:g}{unit} (threshold {rule.operator} {rule.threshold:g}{unit})"


def evaluate_snapshot(rules: Sequence[RuleSpec], probe: Probe) -> list[RuleSpec]:
    """Rules breached by a single probe (used for post-recovery verification)."""
    return [r for r in rules if breaches(r, probe)]
