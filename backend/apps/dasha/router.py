"""API router for Dasha period endpoints."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query

from apps.dasha.schemas import DashaQuery, DashaResponse
from apps.dasha.service import get_dasha_periods
from core.database import get_db
from apps.auth.dependencies import get_current_user

router = APIRouter(prefix="/dasha", tags=["dasha"])


@router.get("", response_model=DashaResponse)
async def api_get_dasha(
    chart_id: str = Query(..., description="Birth chart ID"),
    dasha_type: str = Query("vimsopaka", description="Dasha type"),
    date: Optional[str] = Query(None, description="YYYY-MM-DD to query for a specific date"),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    query_dt: datetime | None = None
    if date:
        try:
            query_dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    return await get_dasha_periods(db, chart_id, dasha_type, query_date=query_dt)


def get_dasha_router():
    return router
