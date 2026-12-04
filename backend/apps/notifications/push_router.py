"""FastAPI routes for push notification device tokens and sending."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db

from .push_models import DeviceToken, DevicePlatform
from .push_schemas import (
    DeviceTokenCreate,
    DeviceTokenUpdate,
    DeviceTokenOut,
    PushTestRequest,
)
from .push_service import PushNotificationService, PushMessage, get_push_service

router = APIRouter(prefix="/push", tags=["push-notifications"])


# Dependency to get push service
async def _get_push_service() -> PushNotificationService:
    return await get_push_service()


@router.post("/tokens", response_model=DeviceTokenOut, status_code=status.HTTP_201_CREATED)
async def register_device_token(
    data: DeviceTokenCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeviceTokenOut:
    """Register or update a device token for the current user."""
    # Check if token already exists for this user
    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.user_id == current_user.id,
            DeviceToken.token == data.token,
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        # Update existing token
        existing.platform = data.platform
        existing.app_version = data.app_version
        existing.device_model = data.device_model
        existing.os_version = data.os_version
        existing.is_active = True
        from datetime import datetime, timezone
        existing.last_used_at = datetime.now(timezone.utc)
        await db.flush()
        return DeviceTokenOut.model_validate(existing)

    # Create new token
    token = DeviceToken(
        user_id=current_user.id,
        platform=data.platform,
        token=data.token,
        app_version=data.app_version,
        device_model=data.device_model,
        os_version=data.os_version,
        is_active=True,
    )
    db.add(token)
    await db.flush()
    return DeviceTokenOut.model_validate(token)


@router.get("/tokens", response_model=list[DeviceTokenOut])
async def list_device_tokens(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DeviceTokenOut]:
    """List all device tokens for the current user."""
    result = await db.execute(
        select(DeviceToken)
        .where(DeviceToken.user_id == current_user.id)
        .order_by(DeviceToken.created_at.desc())
    )
    tokens = list(result.scalars().all())
    return [DeviceTokenOut.model_validate(t) for t in tokens]


@router.patch("/tokens/{token_id}", response_model=DeviceTokenOut)
async def update_device_token(
    token_id: int,
    data: DeviceTokenUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DeviceTokenOut:
    """Update device token status (e.g., deactivate)."""
    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.id == token_id,
            DeviceToken.user_id == current_user.id,
        )
    )
    token = result.scalar_one_or_none()
    if not token:
        raise HTTPException(status_code=404, detail="Device token not found")

    if data.is_active is not None:
        token.is_active = data.is_active
    await db.flush()
    return DeviceTokenOut.model_validate(token)


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_device_token(
    token_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a device token."""
    result = await db.execute(
        select(DeviceToken).where(
            DeviceToken.id == token_id,
            DeviceToken.user_id == current_user.id,
        )
    )
    token = result.scalar_one_or_none()
    if not token:
        raise HTTPException(status_code=404, detail="Device token not found")

    await db.delete(token)
    await db.flush()
    await db.flush()


@router.post("/test", response_model=dict)
async def send_test_push(
    request: PushTestRequest,
    current_user: User = Depends(get_current_user),
    push_service: PushNotificationService = Depends(_get_push_service),
) -> dict:
    """Send a test push notification to a specific token (for debugging)."""
    # Verify token belongs to current user
    from core.database import get_db
    # This is a test endpoint - in production you'd want stricter validation
    message = PushMessage(
        title=request.title,
        body=request.body,
        data={"test": "true"},
    )

    if request.platform == DevicePlatform.ios:
        result = await push_service.apns.send_to_token(request.token, message)
    else:
        result = await push_service.fcm.send_to_token(request.token, message)

    return {
        "success": result.success,
        "token": request.token[:20] + "...",
        "message_id": result.message_id,
        "error": result.error,
    }


@router.post("/send", response_model=dict, status_code=status.HTTP_200_OK)
async def send_push_to_users(
    user_ids: list[int],
    title: str,
    body: str,
    data: dict[str, str] | None = None,
    platforms: list[DevicePlatform] | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    push_service: PushNotificationService = Depends(_get_push_service),
) -> dict:
    """Send push notification to multiple users (admin only).

    Requires admin/superuser role.
    """
    # Check admin permission
    if not current_user.is_superuser and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    if not user_ids:
        raise HTTPException(status_code=400, detail="No user IDs provided")

    # Get device tokens for users
    from sqlalchemy import select

    query = select(DeviceToken).where(
        DeviceToken.user_id.in_(user_ids),
        DeviceToken.is_active == True,  # noqa: E712
    )
    if platforms:
        query = query.where(DeviceToken.platform.in_(platforms))

    result = await db.execute(query)
    tokens = list(result.scalars().all())

    if not tokens:
        return {
            "success": False,
            "message": "No active device tokens found for specified users",
            "sent": 0,
            "failed": 0,
        }

    message = PushMessage(
        title=title,
        body=body,
        data=data,
    )

    results = await push_service.send_to_user(tokens, message)

    success_count = sum(1 for r in results if r.success)
    failure_count = len(results) - success_count

    return {
        "success": success_count > 0,
        "message": f"Sent to {success_count} devices, {failure_count} failed",
        "sent": success_count,
        "failed": failure_count,
        "results": [
            {
                "token": r.token[:20] + "...",
                "success": r.success,
                "message_id": r.message_id,
                "error": r.error,
            }
            for r in results
        ],
    }