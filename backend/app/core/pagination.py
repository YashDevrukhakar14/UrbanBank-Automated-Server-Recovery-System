"""Pagination primitives shared by list endpoints."""

from __future__ import annotations

import math
from typing import Annotated, Any, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


class PageMeta(BaseModel):
    page: int
    page_size: int
    total: int
    pages: int


class Page(BaseModel, Generic[T]):
    items: list[T]
    meta: PageMeta


class PageParams:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=10_000)] = 1,
        page_size: Annotated[int, Query(ge=1, le=200)] = 25,
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


async def paginate(session: AsyncSession, stmt: Select, params: PageParams) -> tuple[list[Any], PageMeta]:
    """Run a count and a bounded page query. Returns rows (scalars if single entity)."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int((await session.execute(count_stmt)).scalar_one())
    result = await session.execute(stmt.limit(params.page_size).offset(params.offset))
    # A single selected entity/column is unwrapped; multi-entity selects stay as rows.
    rows = list(result.scalars().all()) if len(stmt.column_descriptions) == 1 else list(result.all())
    meta = PageMeta(
        page=params.page,
        page_size=params.page_size,
        total=total,
        pages=max(1, math.ceil(total / params.page_size)),
    )
    return rows, meta
