"""Domain vocabularies. Stored as strings; validated by CHECK constraints."""

from __future__ import annotations

from enum import StrEnum


class ServerStatus(StrEnum):
    healthy = "healthy"
    degraded = "degraded"
    unavailable = "unavailable"


class Severity(StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


SEVERITY_RANK: dict[str, int] = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


class AlertStatus(StrEnum):
    firing = "firing"
    resolved = "resolved"


class IncidentStatus(StrEnum):
    detected = "detected"
    acknowledged = "acknowledged"
    investigating = "investigating"
    recovery_in_progress = "recovery_in_progress"
    resolved = "resolved"
    closed = "closed"


OPEN_INCIDENT_STATUSES = (
    IncidentStatus.detected,
    IncidentStatus.acknowledged,
    IncidentStatus.investigating,
    IncidentStatus.recovery_in_progress,
)


class IncidentCategory(StrEnum):
    server_crash = "server_crash"
    network_connectivity = "network_connectivity"
    service_unavailable = "service_unavailable"
    health_check_timeout = "health_check_timeout"
    disk_space = "disk_space"
    memory_exhaustion = "memory_exhaustion"
    cpu_saturation = "cpu_saturation"


# Most fundamental first: when several alerts fire together the incident is
# categorised by the root-most failure (a crash also takes the service down).
CATEGORY_PRECEDENCE: list[str] = [c.value for c in IncidentCategory]


class FaultScenario(StrEnum):
    server_crash = "server_crash"
    cpu_saturation = "cpu_saturation"
    memory_exhaustion = "memory_exhaustion"
    disk_critical = "disk_critical"
    network_failure = "network_failure"
    service_unavailable = "service_unavailable"
    health_check_timeout = "health_check_timeout"


class FaultSeverity(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class RecoveryBehavior(StrEnum):
    recoverable = "recoverable"      # runbook actions clear the fault
    unrecoverable = "unrecoverable"  # actions run but the fault persists -> verification fails
    timeout = "timeout"              # actions hang past their timeout


class FaultStatus(StrEnum):
    active = "active"
    cleared = "cleared"


class ExecutionStatus(StrEnum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    timed_out = "timed_out"
    cancelled = "cancelled"


FINISHED_EXECUTION_STATUSES = (
    ExecutionStatus.succeeded, ExecutionStatus.failed, ExecutionStatus.timed_out, ExecutionStatus.cancelled,
)


class ExecutionTrigger(StrEnum):
    manual = "manual"
    automatic = "automatic"
    retry = "retry"


def check_in(column: str, values) -> str:
    quoted = ", ".join(f"'{v.value if hasattr(v, 'value') else v}'" for v in values)
    return f"{column} IN ({quoted})"
