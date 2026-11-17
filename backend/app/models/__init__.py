"""SQLAlchemy models. Importing this package registers every table on Base.metadata."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import Role
from app.db.base import Base, BigIntPK, JSONType, UTCDateTime, utcnow
from app.models.enums import (
    AlertStatus,
    ExecutionStatus,
    ExecutionTrigger,
    FaultScenario,
    FaultSeverity,
    FaultStatus,
    IncidentCategory,
    IncidentStatus,
    RecoveryBehavior,
    ServerStatus,
    Severity,
    check_in,
)

# --------------------------------------------------------------------------- identity


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(check_in("role", Role), name="role_valid"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=Role.observer.value)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# --------------------------------------------------------------------------- inventory


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    region: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    tier: Mapped[str] = mapped_column(String(20), nullable=False, default="branch")
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    servers: Mapped[list[Server]] = relationship(back_populates="branch", lazy="raise")


class Server(Base):
    __tablename__ = "servers"
    __table_args__ = (
        CheckConstraint(check_in("status", ServerStatus), name="status_valid"),
        Index("ix_servers_branch_status", "branch_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id", ondelete="RESTRICT"), nullable=False)
    hostname: Mapped[str] = mapped_column(String(63), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(45), unique=True, nullable=False)
    os: Mapped[str] = mapped_column(String(60), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(20), nullable=False, default="simulated")
    services: Mapped[list[dict]] = mapped_column(JSONType, nullable=False, default=list)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ServerStatus.healthy.value)
    booted_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_health_check_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    branch: Mapped[Branch] = relationship(back_populates="servers", lazy="raise")


# --------------------------------------------------------------------------- metrics


class MetricSample(Base):
    """Raw observation from an agent. Short retention (RAW_RETENTION_DAYS)."""

    __tablename__ = "metric_samples"
    __table_args__ = (Index("ix_metric_samples_server_time", "server_id", "recorded_at"),
                      Index("ix_metric_samples_time", "recorded_at"))

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    heartbeat: Mapped[bool] = mapped_column(Boolean, nullable=False)
    health_check_ok: Mapped[bool] = mapped_column(Boolean, nullable=False)
    service_up: Mapped[bool] = mapped_column(Boolean, nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    cpu_percent: Mapped[float | None] = mapped_column(Float)
    memory_percent: Mapped[float | None] = mapped_column(Float)
    disk_percent: Mapped[float | None] = mapped_column(Float)
    latency_ms: Mapped[float | None] = mapped_column(Float)
    packet_loss_percent: Mapped[float | None] = mapped_column(Float)


class MetricHourly(Base):
    """Hourly rollup, upserted on ingest. Analytics read only this table."""

    __tablename__ = "metric_hourly"
    __table_args__ = (Index("ix_metric_hourly_hour", "hour"),)

    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True)
    hour: Mapped[datetime] = mapped_column(UTCDateTime, primary_key=True)
    samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cpu_sum: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cpu_max: Mapped[float | None] = mapped_column(Float)
    memory_sum: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    memory_max: Mapped[float | None] = mapped_column(Float)
    disk_max: Mapped[float | None] = mapped_column(Float)
    latency_sum: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


# --------------------------------------------------------------------------- simulation


class FaultInjection(Base):
    __tablename__ = "fault_injections"
    __table_args__ = (
        CheckConstraint(check_in("scenario", FaultScenario), name="scenario_valid"),
        CheckConstraint(check_in("severity", FaultSeverity), name="severity_valid"),
        CheckConstraint(check_in("recovery_behavior", RecoveryBehavior), name="behavior_valid"),
        CheckConstraint(check_in("status", FaultStatus), name="status_valid"),
        # At most one active fault per server.
        Index("uq_fault_injections_active_server", "server_id", unique=True,
              postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    scenario: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    recovery_behavior: Mapped[str] = mapped_column(String(20), nullable=False,
                                                   default=RecoveryBehavior.recoverable.value)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=FaultStatus.active.value)
    note: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    cleared_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cleared_by: Mapped[str | None] = mapped_column(String(80))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


# --------------------------------------------------------------------------- alerting


class AlertRule(Base):
    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint(check_in("severity", Severity), name="severity_valid"),
        CheckConstraint(check_in("operator", [">=", "<="]), name="operator_valid"),
        CheckConstraint(check_in("category", IncidentCategory), name="category_valid"),
        CheckConstraint("consecutive_samples >= 1", name="consecutive_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    metric: Mapped[str] = mapped_column(String(40), nullable=False)
    operator: Mapped[str] = mapped_column(String(2), nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    consecutive_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(check_in("status", AlertStatus), name="status_valid"),
        CheckConstraint(check_in("severity", Severity), name="severity_valid"),
        # Deduplication: one firing alert per (rule, server).
        Index("uq_alerts_firing_fingerprint", "fingerprint", unique=True,
              postgresql_where=text("status = 'firing'"), sqlite_where=text("status = 'firing'")),
        Index("ix_alerts_status_started", "status", "started_at"),
        Index("ix_alerts_server_status", "server_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("alert_rules.id", ondelete="RESTRICT"), nullable=False)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), index=True)
    fingerprint: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=AlertStatus.firing.value)
    message: Mapped[str] = mapped_column(String(300), nullable=False)
    current_value: Mapped[float | None] = mapped_column(Float)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    occurrences: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    acknowledged_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    rule: Mapped[AlertRule] = relationship(lazy="raise")


# --------------------------------------------------------------------------- incidents


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(check_in("status", IncidentStatus), name="status_valid"),
        CheckConstraint(check_in("severity", Severity), name="severity_valid"),
        CheckConstraint(check_in("category", IncidentCategory), name="category_valid"),
        Index("ix_incidents_status_detected", "status", "detected_at"),
        Index("ix_incidents_server_status", "server_id", "status"),
        Index("ix_incidents_detected", "detected_at"),
        Index("ix_incidents_resolved", "resolved_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="RESTRICT"), nullable=False)
    fault_injection_id: Mapped[int | None] = mapped_column(ForeignKey("fault_injections.id", ondelete="SET NULL"))
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default=IncidentStatus.detected.value)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    trigger_snapshot: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    onset_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text)
    resolved_by_recovery: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    escalated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    conditions_cleared_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    origin: Mapped[str] = mapped_column(String(10), nullable=False, default="runtime")
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    server: Mapped[Server] = relationship(lazy="raise")
    assignee: Mapped[User | None] = relationship(lazy="raise")

    @property
    def reference(self) -> str:
        return f"INC-{self.id:05d}"


class IncidentEvent(Base):
    """Timeline entry. Append-only."""

    __tablename__ = "incident_events"
    __table_args__ = (Index("ix_incident_events_incident_time", "incident_id", "created_at"),
                      Index("ix_incident_events_time", "created_at"))

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    data: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    actor: Mapped[User | None] = relationship(lazy="raise")


# --------------------------------------------------------------------------- recovery


class Runbook(Base):
    __tablename__ = "runbooks"
    __table_args__ = (CheckConstraint(check_in("min_role", Role), name="min_role_valid"),
                      CheckConstraint("max_attempts BETWEEN 1 AND 10", name="attempts_range"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    categories: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    steps: Mapped[list[dict]] = mapped_column(JSONType, nullable=False, default=list)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    step_timeout_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    min_role: Mapped[str] = mapped_column(String(20), nullable=False, default=Role.responder.value)
    auto_execute: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)


class RecoveryExecution(Base):
    __tablename__ = "recovery_executions"
    __table_args__ = (
        CheckConstraint(check_in("status", ExecutionStatus), name="status_valid"),
        CheckConstraint(check_in("trigger", ExecutionTrigger), name="trigger_valid"),
        Index("ix_recovery_executions_status_queued", "status", "queued_at"),
        Index("ix_recovery_executions_incident", "incident_id"),
        Index("ix_recovery_executions_finished", "finished_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    runbook_id: Mapped[int] = mapped_column(ForeignKey("runbooks.id", ondelete="RESTRICT"), nullable=False)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ExecutionStatus.pending.value)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    trigger: Mapped[str] = mapped_column(String(20), nullable=False, default=ExecutionTrigger.manual.value)
    triggered_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    queued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    step_results: Mapped[list[dict]] = mapped_column(JSONType, nullable=False, default=list)
    verification: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    error: Mapped[str | None] = mapped_column(Text)

    runbook: Mapped[Runbook] = relationship(lazy="raise")
    triggered_by: Mapped[User | None] = relationship(lazy="raise")


# --------------------------------------------------------------------------- audit & config


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_time", "created_at"),
                      Index("ix_audit_events_entity", "entity_type", "entity_id"))

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Snapshot of the actor label so the trail survives user deletion.
    actor_label: Mapped[str] = mapped_column(String(254), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(40))
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    detail: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    request_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict | list | str | int | float | bool | None] = mapped_column(JSONType)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


__all__ = [
    "Alert",
    "AlertRule",
    "AuditEvent",
    "Branch",
    "FaultInjection",
    "Incident",
    "IncidentEvent",
    "MetricHourly",
    "MetricSample",
    "RecoveryExecution",
    "Runbook",
    "Server",
    "Setting",
    "UniqueConstraint",
    "User",
]
