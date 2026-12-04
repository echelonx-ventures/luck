"""FastAPI routes for in-app notifications and push notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db

from .schemas import NotificationList, NotificationOut
from .service import NotificationService
from .push_router import router as push_router

router = APIRouter(prefix="/notifications", tags=["notifications"])

# Include push notification routes
router.include_router(push_router)


def _get_service(db: AsyncSession = Depends(get_db)) -> NotificationService:
    return NotificationService(db)


@router.get("", response_model=NotificationList)
async def list_notifications(
    unread_only: bool = Query(False, description="Only unread notifications"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    service: NotificationService = Depends(_get_service),
) -> NotificationList:
    items, total, unread_count = await service.list_for_user(
        current_user.id, unread_only=unread_only, limit=limit, offset=offset,
    )
    return NotificationList(
        items=[NotificationOut.model_validate(n) for n in items],
        total=total,
        unread_count=unread_count,
    )


@router.get("/unread-count")
async def unread_count(
    current_user: User = Depends(get_current_user),
    service: NotificationService = Depends(_get_service),
) -> dict:
    _, _, unread_count = await service.list_for_user(current_user.id, limit=1)
    return {"unread_count": unread_count}


@router.post("/{notification_id}/read", response_model=NotificationOut)
async def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    service: NotificationService = Depends(_get_service),
) -> NotificationOut:
    notif = await service.mark_read(notification_id, current_user.id)
    if notif is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return NotificationOut.model_validate(notif)


@router.post("/read-all")
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    service: NotificationService = Depends(_get_service),
) -> dict:
    count = await service.mark_all_read(current_user.id)
    return {"detail": f"{count} notifications marked as read"}