from __future__ import annotations

from typing import Literal

from fastapi import APIRouter

from app.modules.analytics import service
from app.modules.auth.deps import CurrentUser, DbSession

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/reliability")
async def reliability(_: CurrentUser, db: DbSession, window: Literal["24h", "7d", "30d"] = "7d") -> dict:
    return await service.summary(db, window)
