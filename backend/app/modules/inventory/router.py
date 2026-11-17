from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, PageParams
from app.modules.auth.deps import CurrentUser, DbSession
from app.modules.inventory import service
from app.modules.inventory.schemas import BranchDetail, BranchSummary, MetricSeries, ServerDetail, ServerSummary

router = APIRouter(tags=["inventory"])
StatusFilter = Literal["healthy", "degraded", "unavailable"]


@router.get("/branches", response_model=list[BranchSummary])
async def list_branches(
    _: CurrentUser, db: DbSession,
    q: Annotated[str | None, Query(max_length=80)] = None,
    region: Annotated[str | None, Query(max_length=20)] = None,
    status: StatusFilter | None = None,
):
    return await service.list_branches(db, q=q, region=region, status=status)


@router.get("/branches/{branch_id}", response_model=BranchDetail)
async def get_branch(branch_id: int, _: CurrentUser, db: DbSession):
    return await service.get_branch(db, branch_id)


@router.get("/servers", response_model=Page[ServerSummary])
async def list_servers(
    _: CurrentUser, db: DbSession, params: Annotated[PageParams, Depends()],
    branch_id: int | None = None, status: StatusFilter | None = None,
    role: Annotated[str | None, Query(max_length=40)] = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
):
    items, meta = await service.list_servers(db, params, branch_id=branch_id, status=status, role=role, q=q)
    return Page(items=items, meta=meta)


@router.get("/servers/{server_id}", response_model=ServerDetail)
async def get_server(server_id: int, _: CurrentUser, db: DbSession):
    return await service.get_server(db, server_id)


@router.get("/servers/{server_id}/metrics", response_model=MetricSeries)
async def server_metrics(server_id: int, _: CurrentUser, db: DbSession,
                         window: Literal["1h", "24h", "7d"] = "1h"):
    return await service.server_metrics(db, server_id, window)
