"""Admin endpoints for testing email configuration."""

from __future__ import annotations

import secrets

from apps.auth.dependencies import get_current_user, requires_permission
from apps.auth.models import User
from apps.email.service import EmailService
from core.config import Settings
from core.database import get_db
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/admin/email", tags=["admin/email"])


@router.post("/test", summary="Send a test email")
async def test_email(
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _ = Depends(requires_permission("settings:write")),
):
    """Send a test email to verify the SMTP configuration."""
    to = body.get("to") or current_user.email
    if not to:
        raise HTTPException(status_code=400, detail="Recipient email is required")

    email_service = EmailService(Settings(), db=db)
    # Generate a one-time random token instead of a hardcoded string
    test_token = secrets.token_urlsafe(32)
    result = await email_service.send_password_reset(
        to=to,
        name=current_user.name or "Admin",
        reset_token=test_token,
    )
    if result.sent:
        return {"ok": True, "message": f"Test email sent to {to}"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send test email")
