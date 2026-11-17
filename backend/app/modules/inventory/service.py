"""Branch and server directory queries. All lists use a bounded number of queries."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.pagination import PageParams, paginate
from app.models import Branch, FaultInjection, Incident, MetricHourly, MetricSample, Server
from app.models.enums import OPEN_INCIDENT_STATUSES, FaultStatus, ServerStatus
from app.modules.inventory.schemas import (
    BranchDetail,
    BranchSummary,
    FaultBrief,
    IncidentBrief,
    MetricPoint,
    MetricSeries,
    SampleRead,
    ServerDetail,
    ServerSummary,
    ServiceState,
)

STATUS_RANK = {ServerStatus.healthy.value: 0, ServerStatus.degraded.value: 1, ServerStatus.unavailable.value: 2}
OPEN = [s.value for s in OPEN_INCIDENT_STATUSES]
WINDOWS = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}


def _latest_sample_id():
    return (
        select(MetricSample.id)
        .where(MetricSample.server_id == Server.id)
        .order_by(MetricSample.recorded_at.desc(), MetricSample.id.desc())
        .limit(1)
        .correlate(Server)
        .scalar_subquery()
    )


def _server_stmt():
    return (
        select(Server, Branch.code, Branch.name, MetricSample)
        .join(Branch, Branch.id == Server.branch_id)
        .outerjoin(MetricSample, MetricSample.id == _latest_sample_id())
    )


def _uptime(server: Server, latest: MetricSample | None, now: datetime) -> float | None:
    if latest is None or not latest.heartbeat:
        return None
    return max(0.0, (now - server.booted_at).total_seconds())


def _server_summary(row, now: datetime) -> ServerSummary:
    server, code, name, latest = row
    return ServerSummary(
        id=server.id, hostname=server.hostname, role=server.role, ip_address=server.ip_address, os=server.os,
        agent_type=server.agent_type, status=server.status, branch_id=server.branch_id, branch_code=code,
        branch_name=name, last_heartbeat_at=server.last_heartbeat_at,
        last_health_check_at=server.last_health_check_at, uptime_seconds=_uptime(server, latest, now),
        latest=SampleRead.model_validate(latest) if latest else None,
    )


def ratio(available: int | None, total: int | None) -> float | None:
    """Availability ratio; ``None`` (not 100%) when there is no data."""
    if not total:
        return None
    return round(available / total, 6)


async def availability_by(session: AsyncSession, group_col, since: datetime) -> dict[int, float | None]:
    stmt = (
        select(group_col, func.sum(MetricHourly.available_samples), func.sum(MetricHourly.samples))
        .join(Server, Server.id == MetricHourly.server_id)
        .where(MetricHourly.hour >= since)
        .group_by(group_col)
    )
    return {key: ratio(a, t) for key, a, t in await session.execute(stmt)}


def _incident_brief(incident: Incident, hostname: str) -> IncidentBrief:
    return IncidentBrief(
        id=incident.id, reference=incident.reference, title=incident.title, severity=incident.severity,
        status=incident.status, category=incident.category, detected_at=incident.detected_at,
        server_id=incident.server_id, hostname=hostname,
    )


async def _branch_aggregates(session: AsyncSession, branch_ids: list[int] | None = None):
    counts: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    stmt = select(Server.branch_id, Server.status, func.count()).group_by(Server.branch_id, Server.status)
    if branch_ids is not None:
        stmt = stmt.where(Server.branch_id.in_(branch_ids))
    for branch_id, status, count in await session.execute(stmt):
        counts[branch_id][status] = count

    inc_stmt = (
        select(Server.branch_id, func.count(Incident.id))
        .join(Server, Server.id == Incident.server_id)
        .where(Incident.status.in_(OPEN))
        .group_by(Server.branch_id)
    )
    open_incidents = dict((await session.execute(inc_stmt)).all())
    availability = await availability_by(session, Server.branch_id, datetime.now(UTC) - timedelta(hours=24))
    return counts, open_incidents, availability


def _branch_status(counts: dict[str, int]) -> str:
    if counts.get(ServerStatus.unavailable.value):
        return ServerStatus.unavailable.value
    if counts.get(ServerStatus.degraded.value):
        return ServerStatus.degraded.value
    return ServerStatus.healthy.value


def _branch_summary(branch: Branch, counts, open_incidents, availability) -> BranchSummary:
    c = counts.get(branch.id, {})
    return BranchSummary(
        id=branch.id, code=branch.code, name=branch.name, city=branch.city, state=branch.state,
        region=branch.region, tier=branch.tier, status=_branch_status(c),
        servers_total=sum(c.values()), servers_healthy=c.get("healthy", 0),
        servers_degraded=c.get("degraded", 0), servers_unavailable=c.get("unavailable", 0),
        open_incidents=open_incidents.get(branch.id, 0), availability_24h=availability.get(branch.id),
    )


async def list_branches(session: AsyncSession, *, q: str | None, region: str | None,
                        status: str | None) -> list[BranchSummary]:
    stmt = select(Branch).order_by(Branch.code)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(Branch.name.ilike(like), Branch.code.ilike(like), Branch.city.ilike(like)))
    if region:
        stmt = stmt.where(Branch.region == region)
    branches = list((await session.execute(stmt)).scalars())
    counts, open_incidents, availability = await _branch_aggregates(session)
    items = [_branch_summary(b, counts, open_incidents, availability) for b in branches]
    if status:
        items = [i for i in items if i.status == status]
    return items


async def get_branch(session: AsyncSession, branch_id: int) -> BranchDetail:
    branch = await session.get(Branch, branch_id)
    if branch is None:
        raise NotFoundError("Branch not found")
    now = datetime.now(UTC)
    counts, open_incidents, availability = await _branch_aggregates(session, [branch_id])
    summary = _branch_summary(branch, counts, open_incidents, availability)
    rows = (await session.execute(_server_stmt().where(Server.branch_id == branch_id).order_by(Server.hostname))).all()
    incident_rows = (await session.execute(
        select(Incident, Server.hostname).join(Server, Server.id == Incident.server_id)
        .where(Server.branch_id == branch_id).order_by(Incident.detected_at.desc()).limit(20)
    )).all()
    avail_7d = await availability_by(session, Server.branch_id, now - timedelta(days=7))
    return BranchDetail(
        **summary.model_dump(), latitude=branch.latitude, longitude=branch.longitude,
        availability_7d=avail_7d.get(branch_id),
        servers=[_server_summary(r, now) for r in rows],
        incidents=[_incident_brief(i, h) for i, h in incident_rows],
    )


async def list_servers(session: AsyncSession, params: PageParams, *, branch_id: int | None, status: str | None,
                       role: str | None, q: str | None):
    stmt = _server_stmt()
    if branch_id:
        stmt = stmt.where(Server.branch_id == branch_id)
    if status:
        stmt = stmt.where(Server.status == status)
    if role:
        stmt = stmt.where(Server.role == role)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(Server.hostname.ilike(like), Server.ip_address.ilike(like), Branch.name.ilike(like)))
    rank = {"unavailable": 0, "degraded": 1, "healthy": 2}
    from sqlalchemy import case

    stmt = stmt.order_by(case(rank, value=Server.status, else_=3), Server.hostname)
    rows, meta = await paginate(session, stmt, params)
    now = datetime.now(UTC)
    return [_server_summary(r, now) for r in rows], meta


def service_states(server: Server, latest: MetricSample | None) -> list[ServiceState]:
    out = []
    for svc in server.services:
        if latest is None:
            status = "unknown"
        elif not latest.heartbeat:
            status = "down"
        elif svc.get("critical"):
            status = "up" if latest.service_up else "down"
        else:
            status = "up"
        out.append(ServiceState(name=svc["name"], port=svc["port"], critical=bool(svc.get("critical")),
                                status=status))
    return out


async def get_server(session: AsyncSession, server_id: int) -> ServerDetail:
    row = (await session.execute(_server_stmt().where(Server.id == server_id))).first()
    if row is None:
        raise NotFoundError("Server not found")
    now = datetime.now(UTC)
    server, _, _, latest = row
    fault = (await session.execute(
        select(FaultInjection).where(FaultInjection.server_id == server_id,
                                     FaultInjection.status == FaultStatus.active.value)
    )).scalar_one_or_none()
    incident = (await session.execute(
        select(Incident).where(Incident.server_id == server_id, Incident.status.in_(OPEN))
        .order_by(Incident.detected_at.desc()).limit(1)
    )).scalar_one_or_none()
    availability = await availability_by(session, Server.id, now - timedelta(hours=24))
    summary = _server_summary(row, now)
    return ServerDetail(
        **summary.model_dump(), services=service_states(server, latest), booted_at=server.booted_at,
        created_at=server.created_at, active_fault=FaultBrief.model_validate(fault) if fault else None,
        open_incident=_incident_brief(incident, server.hostname) if incident else None,
        availability_24h=availability.get(server_id),
    )


async def server_metrics(session: AsyncSession, server_id: int, window: str) -> MetricSeries:
    server = await session.get(Server, server_id)
    if server is None:
        raise NotFoundError("Server not found")
    since = datetime.now(UTC) - WINDOWS[window]
    source = "Simulated agent" if server.agent_type == "simulated" else server.agent_type
    if window == "1h":
        samples = (await session.execute(
            select(MetricSample).where(MetricSample.server_id == server_id, MetricSample.recorded_at >= since)
            .order_by(MetricSample.recorded_at.asc()).limit(1500)
        )).scalars()
        points = [MetricPoint(t=s.recorded_at, cpu=s.cpu_percent, memory=s.memory_percent, disk=s.disk_percent,
                              latency=s.latency_ms, available=1.0 if s.available else 0.0) for s in samples]
        return MetricSeries(server_id=server_id, window=window, resolution="raw", source=source, points=points)

    rows = (await session.execute(
        select(MetricHourly).where(MetricHourly.server_id == server_id, MetricHourly.hour >= since)
        .order_by(MetricHourly.hour.asc())
    )).scalars()
    points = []
    for r in rows:
        n = r.data_samples or None
        points.append(MetricPoint(
            t=r.hour, cpu=round(r.cpu_sum / n, 2) if n else None, memory=round(r.memory_sum / n, 2) if n else None,
            disk=r.disk_max, latency=round(r.latency_sum / n, 1) if n else None,
            available=ratio(r.available_samples, r.samples),
        ))
    return MetricSeries(server_id=server_id, window=window, resolution="hourly", source=source, points=points)
