"""Router for Transit readings."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from apps.transit.schemas import TransitQuery, TransitReadingResponse, TransitResponse
from apps.transit.service import calculate_transits, get_transit_readings, store_transit_readings

from core.database import get_db


def get_transit_router() -> APIRouter:
    """Create and return the transit API router."""
    router = APIRouter(prefix="/transit", tags=["transit"])

    @router.post("", response_model=TransitResponse, status_code=status.HTTP_200_OK)
    async def compute_transits(
        query: TransitQuery,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ):
        """Compute and return transit readings for a birth chart on a specific date."""
        # Verify ownership
        from apps.chart.service import get_chart
        chart = await get_chart(db, query.chart_id, current_user.id)
        if chart.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your chart")

        # Calculate transits
        transits = await calculate_transits(query.chart_id, query.transit_date, db)

        # Store if we have results
        if transits:
            await store_transit_readings(query.chart_id, query.transit_date, transits, db)

        # Get all readings for this date
        readings = await get_transit_readings(query.chart_id, query.transit_date, db)

        reading_responses = [TransitReadingResponse.model_validate(r) for r in readings]

        # Create a summary
        if reading_responses:
            planets = list({r.transiting_planet for r in reading_responses})
            summary = f"Transits on {query.transit_date}: active transits from {', '.join(planets)}"
        else:
            summary = "No significant transits found for this date."

        return TransitResponse(
            chart_id=query.chart_id,
            transit_date=query.transit_date,
            transits=reading_responses,
            summary=summary,
        )

    return router
