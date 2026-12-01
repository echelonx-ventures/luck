"""API router for Birth Chart endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from apps.auth.schemas import UserOut as UserResponse
from apps.chart.schemas import (
    BirthChartCreate,
    BirthChartResponse,
    BirthChartUpdate,
)
from apps.chart.models import BirthChart as Chart
from apps.chart.service import (
    create_chart,
    get_chart,
    list_charts,
    update_chart,
    delete_chart,
    recalculate_chart,
)
from core.database import get_db
from core.pagination import PaginatedResponse
from apps.auth.dependencies import get_current_user

router = APIRouter(prefix="/charts", tags=["charts"])


@router.post("", response_model=BirthChartResponse, status_code=status.HTTP_201_CREATED)
async def api_create_chart(
    data: BirthChartCreate,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await create_chart(db, current_user, data)


@router.get("", response_model=PaginatedResponse[BirthChartResponse])
async def api_list_charts(
    page: int = 1,
    per_page: int = 20,
    search: str | None = None,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    from sqlalchemy import select, func

    # Build query with optional search
    query = select(Chart)
    count_query = select(func.count(Chart.id))

    # Filter by user access
    if hasattr(current_user, 'is_superuser') and current_user.is_superuser:
        query = query.where(Chart.tenant_id == current_user.tenant_id)
        count_query = count_query.where(Chart.tenant_id == current_user.tenant_id)
    else:
        query = query.where(Chart.user_id == current_user.id)
        count_query = count_query.where(Chart.user_id == current_user.id)

    # Apply search filter
    if search:
        pattern = f"%{search}%"
        query = query.where(Chart.name.ilike(pattern))
        count_query = count_query.where(Chart.name.ilike(pattern))

    # Total count
    result = await db.execute(count_query)
    total = result.scalar_one() or 0

    # Paginated results
    offset = (page - 1) * per_page
    query = query.order_by(Chart.created_at.desc()).offset(offset).limit(per_page)
    result = await db.execute(query)
    charts = result.scalars().all()

    items = [BirthChartResponse.model_validate(c) for c in charts]
    return PaginatedResponse.create(items, total, page, per_page)


@router.get("/{chart_id}", response_model=BirthChartResponse)
async def api_get_chart(
    chart_id: str,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await get_chart(db, chart_id, current_user.id)


@router.put("/{chart_id}", response_model=BirthChartResponse)
async def api_update_chart(
    chart_id: str,
    data: BirthChartUpdate,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await update_chart(db, chart_id, current_user.id, data)


@router.delete("/{chart_id}", status_code=status.HTTP_200_OK)
async def api_delete_chart(
    chart_id: str,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await delete_chart(db, chart_id, current_user.id)


@router.post("/{chart_id}/recalculate", response_model=BirthChartResponse)
async def api_recalculate_chart(
    chart_id: str,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await recalculate_chart(db, chart_id, current_user.id)


# Export for wiring into the app
def get_chart_router():
    return router
