"""Router for Yoga readings."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from apps.yoga.schemas import YogaQuery, YogaReadingResponse, YogaResponse
from apps.yoga.service import calculate_yogas, get_yoga_readings, store_yoga_readings

from core.database import get_db


def get_yoga_router() -> APIRouter:
    """Create and return the yoga API router."""
    router = APIRouter(prefix="/yoga", tags=["yoga"])

    @router.post("", response_model=YogaResponse, status_code=status.HTTP_200_OK)
    async def compute_yogas(
        query: YogaQuery,
        db: AsyncSession = Depends(get_db),
        current_user: User = Depends(get_current_user),
    ):
        """Compute and return Vedic yoga readings for a birth chart."""
        # Verify ownership
        from apps.chart.service import get_chart
        chart = await get_chart(db, query.chart_id, current_user.id)
        if chart.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your chart")

        # Calculate yogas
        yogas = await calculate_yogas(query.chart_id, db)

        # Store
        if yogas:
            readings = await store_yoga_readings(query.chart_id, yogas, db)
        else:
            readings = []

        # Build response
        yoga_responses = []
        for r in readings:
            planets = []
            houses = []
            if r.involved_planets:
                import json
                planets = json.loads(r.involved_planets)
            if r.involved_houses:
                import json
                houses = json.loads(r.involved_houses)

            yoga_responses.append(YogaReadingResponse(
                id=r.id,
                chart_id=r.chart_id,
                yoga_name=r.yoga_name,
                yoga_type=r.yoga_type,
                description=r.description,
                involved_planets=planets,
                involved_houses=houses,
                strength=r.strength,
                is_active=r.is_active,
            ))

        summary = f"Found {len(yoga_responses)} yoga(s) in this chart."
        if yoga_responses:
            names = [y.yoga_name for y in yoga_responses]
            summary += f" Active yogas: {', '.join(names)}."

        return YogaResponse(
            chart_id=query.chart_id,
            yogas=yoga_responses,
            summary=summary,
        )

    return router
