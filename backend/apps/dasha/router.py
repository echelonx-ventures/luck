"""API router for Dasha period endpoints."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query

from apps.auth.dependencies import get_current_user
from apps.dasha.schemas import DashaResponse
from apps.dasha.service import get_dasha_periods
from core.database import get_db

router = APIRouter(prefix="/dasha", tags=["dasha"])


@router.get("", response_model=DashaResponse)
async def api_get_dasha(
    chart_id: str = Query(..., description="Birth chart ID"),
    dasha_type: str = Query("vimsopaka", description="Dasha type"),
    date: str | None = Query(None, description="YYYY-MM-DD to query for a specific date"),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    query_dt: datetime | None = None
    if date:
        try:
            query_dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError:
            pass

    return await get_dasha_periods(db, chart_id, dasha_type, query_date=query_dt)


def get_dasha_router():
    return router
