from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, or_, select

from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, paginate
from app.core.security import Permission
from app.models import Alert, AlertRule, Branch, Incident, Server, User
from app.models.enums import AlertStatus, Severity
from app.modules.audit import service as audit
from app.modules.auth.deps import CurrentUser, DbSession, require_permission
from app.modules.monitoring.rules import RULE_METRICS

router = APIRouter(tags=["alerts"])


class AlertRead(BaseModel):
    id: int
    rule_id: int
    rule_key: str
    rule_name: str
    category: str
    server_id: int
    hostname: str
    branch_id: int
    branch_code: str
    incident_id: int | None
    incident_reference: str | None
    severity: str
    status: str
    message: str
    current_value: float | None
    started_at: datetime
    last_seen_at: datetime
    resolved_at: datetime | None
    occurrences: int
    acknowledged_at: datetime | None


class AlertCounts(BaseModel):
    firing: int
    firing_by_severity: dict[str, int]
    resolved_24h: int


class RuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    name: str
    description: str
    metric: str
    operator: str
    threshold: float
    consecutive_samples: int
    severity: Severity
    category: str
    enabled: bool
    updated_at: datetime
    firing: int = 0


class RuleUpdate(BaseModel):
    threshold: float | None = Field(default=None, ge=0, le=100_000)
    consecutive_samples: int | None = Field(default=None, ge=1, le=20)
    severity: Severity | None = None
    enabled: bool | None = None


SEVERITY_ORDER = case({"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}, value=Alert.severity, else_=5)


def _row(row) -> AlertRead:
    alert, rule_key, rule_name, category, hostname, branch_id, branch_code = row
    return AlertRead(
        id=alert.id, rule_id=alert.rule_id, rule_key=rule_key, rule_name=rule_name, category=category,
        server_id=alert.server_id, hostname=hostname, branch_id=branch_id, branch_code=branch_code,
        incident_id=alert.incident_id,
        incident_reference=f"INC-{alert.incident_id:05d}" if alert.incident_id else None,
        severity=alert.severity, status=alert.status, message=alert.message, current_value=alert.current_value,
        started_at=alert.started_at, last_seen_at=alert.last_seen_at, resolved_at=alert.resolved_at,
        occurrences=alert.occurrences, acknowledged_at=alert.acknowledged_at,
    )


@router.get("/alerts", response_model=Page[AlertRead])
async def list_alerts(
    _: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
    status: Literal["firing", "resolved"] | None = None,
    severity: Annotated[list[Severity] | None, Query()] = None,
    server_id: int | None = None, branch_id: int | None = None, incident_id: int | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
):
    stmt = (
        select(Alert, AlertRule.key, AlertRule.name, AlertRule.category, Server.hostname, Branch.id, Branch.code)
        .join(AlertRule, AlertRule.id == Alert.rule_id)
        .join(Server, Server.id == Alert.server_id)
        .join(Branch, Branch.id == Server.branch_id)
    )
    if status:
        stmt = stmt.where(Alert.status == status)
    if severity:
        stmt = stmt.where(Alert.severity.in_([s.value for s in severity]))
    if server_id:
        stmt = stmt.where(Alert.server_id == server_id)
    if branch_id:
        stmt = stmt.where(Branch.id == branch_id)
    if incident_id:
        stmt = stmt.where(Alert.incident_id == incident_id)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(Alert.message.ilike(like), Server.hostname.ilike(like)))
    order = [Alert.started_at.desc()] if status == "resolved" else [SEVERITY_ORDER, Alert.started_at.desc()]
    rows, meta = await paginate(db, stmt.order_by(*order, Alert.id.desc()), params)
    return Page(items=[_row(r) for r in rows], meta=meta)


@router.get("/alerts/summary", response_model=AlertCounts)
async def alert_summary(_: CurrentUser, db: DbSession):
    by_sev = dict((await db.execute(
        select(Alert.severity, func.count()).where(Alert.status == AlertStatus.firing.value).group_by(Alert.severity)
    )).all())
    from datetime import timedelta

    resolved = (await db.execute(
        select(func.count()).where(Alert.status == AlertStatus.resolved.value,
                                   Alert.resolved_at >= datetime.now(UTC) - timedelta(hours=24))
    )).scalar_one()
    return AlertCounts(firing=sum(by_sev.values()),
                       firing_by_severity={s.value: by_sev.get(s.value, 0) for s in Severity},
                       resolved_24h=resolved)


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertRead)
async def acknowledge_alert(
    alert_id: int, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.incidents_manage)),
):
    alert = await db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError("Alert not found")
    if alert.acknowledged_at is not None:
        raise ConflictError("Alert already acknowledged")
    alert.acknowledged_at = datetime.now(UTC)
    alert.acknowledged_by_id = actor.id
    audit.record(db, action="alert.acknowledged", entity_type="alert", entity_id=alert.id,
                 summary=f"Acknowledged alert: {alert.message}", actor=actor, request=request)
    await db.commit()
    row = (await db.execute(
        select(Alert, AlertRule.key, AlertRule.name, AlertRule.category, Server.hostname, Branch.id, Branch.code)
        .join(AlertRule, AlertRule.id == Alert.rule_id).join(Server, Server.id == Alert.server_id)
        .join(Branch, Branch.id == Server.branch_id).where(Alert.id == alert_id)
    )).one()
    return _row(row)


@router.get("/alert-rules", response_model=list[RuleRead])
async def list_rules(_: CurrentUser, db: DbSession):
    firing = dict((await db.execute(
        select(Alert.rule_id, func.count()).where(Alert.status == AlertStatus.firing.value).group_by(Alert.rule_id)
    )).all())
    rules = (await db.execute(select(AlertRule).order_by(AlertRule.category, AlertRule.threshold))).scalars()
    out = []
    for rule in rules:
        item = RuleRead.model_validate(rule)
        item.firing = firing.get(rule.id, 0)
        out.append(item)
    return out


@router.patch("/alert-rules/{rule_id}", response_model=RuleRead)
async def update_rule(
    rule_id: int, body: RuleUpdate, request: Request, db: DbSession,
    actor: User = Depends(require_permission(Permission.alert_rules_manage)),
):
    rule = await db.get(AlertRule, rule_id)
    if rule is None:
        raise NotFoundError("Alert rule not found")
    changes = body.model_dump(exclude_unset=True)
    if rule.metric in {"heartbeat", "health_check_ok", "service_up"} and "threshold" in changes:
        raise ConflictError("Thresholds of boolean health signals cannot be changed")
    if rule.metric.endswith("_percent") and changes.get("threshold", 0) > 100:
        raise ConflictError("Percentage thresholds must be between 0 and 100")
    before = {k: getattr(rule, k) for k in changes}
    for key, value in changes.items():
        setattr(rule, key, value.value if hasattr(value, "value") else value)
    audit.record(db, action="alert_rule.updated", entity_type="alert_rule", entity_id=rule.id,
                 summary=f"Updated rule '{rule.name}'", actor=actor,
                 detail={"before": before, "after": {k: getattr(rule, k) for k in changes}}, request=request)
    await db.commit()
    await db.refresh(rule)
    return RuleRead.model_validate(rule)


@router.get("/alert-rules/metrics")
async def rule_metrics(_: CurrentUser) -> dict[str, str]:
    return RULE_METRICS


__all__ = ["Incident", "router"]
