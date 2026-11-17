from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SampleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    recorded_at: datetime
    heartbeat: bool
    health_check_ok: bool
    service_up: bool
    available: bool
    cpu_percent: float | None
    memory_percent: float | None
    disk_percent: float | None
    latency_ms: float | None
    packet_loss_percent: float | None


class ServiceState(BaseModel):
    name: str
    port: int
    critical: bool
    status: str  # up | down | unknown


class ServerSummary(BaseModel):
    id: int
    hostname: str
    role: str
    ip_address: str
    os: str
    agent_type: str
    status: str
    branch_id: int
    branch_code: str
    branch_name: str
    last_heartbeat_at: datetime | None
    last_health_check_at: datetime | None
    uptime_seconds: float | None
    latest: SampleRead | None


class FaultBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scenario: str
    severity: str
    recovery_behavior: str
    started_at: datetime


class IncidentBrief(BaseModel):
    id: int
    reference: str
    title: str
    severity: str
    status: str
    category: str
    detected_at: datetime
    server_id: int
    hostname: str


class ServerDetail(ServerSummary):
    services: list[ServiceState]
    booted_at: datetime
    created_at: datetime
    active_fault: FaultBrief | None
    open_incident: IncidentBrief | None
    availability_24h: float | None


class BranchSummary(BaseModel):
    id: int
    code: str
    name: str
    city: str
    state: str
    region: str
    tier: str
    status: str
    servers_total: int
    servers_healthy: int
    servers_degraded: int
    servers_unavailable: int
    open_incidents: int
    availability_24h: float | None


class BranchDetail(BranchSummary):
    latitude: float | None
    longitude: float | None
    availability_7d: float | None
    servers: list[ServerSummary]
    incidents: list[IncidentBrief]


class MetricPoint(BaseModel):
    t: datetime
    cpu: float | None
    memory: float | None
    disk: float | None
    latency: float | None
    available: float | None  # 1/0 for raw, ratio for rollups


class MetricSeries(BaseModel):
    server_id: int
    window: str
    resolution: str  # raw | hourly
    source: str  # simulated agent label
    points: list[MetricPoint]
