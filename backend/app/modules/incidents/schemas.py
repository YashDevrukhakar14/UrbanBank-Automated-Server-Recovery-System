from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import IncidentStatus
from app.modules.auth.schemas import UserBrief


class IncidentListItem(BaseModel):
    id: int
    reference: str
    title: str
    category: str
    severity: str
    status: str
    server_id: int
    hostname: str
    branch_id: int
    branch_code: str
    branch_name: str
    detected_at: datetime
    resolved_at: datetime | None
    assignee_id: int | None
    escalated: bool
    origin: str
    age_seconds: float


class TimelineEvent(BaseModel):
    id: int
    kind: str
    message: str
    actor: UserBrief | None
    data: dict
    created_at: datetime


class ExecutionBrief(BaseModel):
    id: int
    runbook_id: int
    runbook_name: str
    status: str
    attempt: int
    trigger: str
    queued_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    step_results: list[dict]
    verification: dict
    error: str | None


class LinkedAlert(BaseModel):
    id: int
    rule_name: str
    severity: str
    status: str
    message: str
    current_value: float | None
    started_at: datetime
    resolved_at: datetime | None


class RunbookOption(BaseModel):
    id: int
    key: str
    name: str
    description: str
    steps: list[dict]
    max_attempts: int
    min_role: str
    allowed: bool


class IncidentDetail(BaseModel):
    id: int
    reference: str
    title: str
    description: str
    category: str
    severity: str
    status: str
    origin: str
    server: dict
    branch: dict
    onset_at: datetime
    detected_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    conditions_cleared_at: datetime | None
    time_to_detect_seconds: float
    time_to_resolve_seconds: float | None
    assignee: UserBrief | None
    escalated: bool
    resolved_by_recovery: bool
    resolution_summary: str | None
    trigger_snapshot: dict
    fault: dict | None
    alerts: list[LinkedAlert]
    executions: list[ExecutionBrief]
    runbooks: list[RunbookOption]
    allowed_transitions: list[str]


class TransitionRequest(BaseModel):
    status: IncidentStatus
    note: str | None = Field(default=None, max_length=1000)


class AssignRequest(BaseModel):
    assignee_id: int | None


class NoteRequest(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class ResolveRequest(BaseModel):
    summary: str = Field(min_length=5, max_length=4000)


class RecoveryRequest(BaseModel):
    runbook_id: int
