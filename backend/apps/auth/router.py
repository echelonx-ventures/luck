"""FastAPI routes for authentication."""

from __future__ import annotations

import logging

from apps.email.service import EmailService
from core.config import Settings, settings
from core.database import get_db
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .dependencies import get_current_user
from .models import User
from .schemas import (
    AuthResponse,
    ChangePassword,
    DataDeleteRequest,
    DataDeleteResponse,
    DataExportRequest,
    DataExportResponse,
    ForgotPasswordRequest,
    LoginChallengeResponse,
    RefreshRequest,
    RegisterResponse,
    ResetPasswordRequest,
    TokenResponse,
    TwoFADisableRequest,
    TwoFASetupResponse,
    TwoFAVerifyRequest,
    TwoFAVerifyResponse,
    UserCreate,
    UserLogin,
    UserOut,
)
from .service import AuthService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

AUTH_COOKIE_NAME = "luck_token"


def _set_auth_cookie(response: Response, token: str) -> None:
    """Set an httpOnly, Secure, SameSite=Strict auth cookie.

    The cookie lets the Next.js middleware authenticate server-side
    without exposing the token to JavaScript.
    """
    secure_flag = "Secure; " if not getattr(settings, "debug", False) else ""
    max_age = getattr(settings, "jwt_expire_minutes", 1440) * 60
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="strict",
        secure="Secure" in secure_flag,
    )


# ── dependency helpers ───────────────────────────────────────────────────────

def _get_service(session: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(session)


def _get_email_service() -> EmailService:
    return EmailService(Settings())


# ── endpoints ────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    body: UserCreate,
    response: Response,
    service: AuthService = Depends(_get_service),
):
    user, access, refresh = await service.register(
        body.email, body.password, body.name, body.role
    )
    await service.session.commit()
    _set_auth_cookie(response, access)
    return RegisterResponse(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.post("/login")
async def login(
    body: UserLogin,
    response: Response,
    service: AuthService = Depends(_get_service),
):
    user, access, refresh = await service.login(
        body.email, body.password, body.totp_code
    )
    if access is None or refresh is None:
        # Account has 2FA enabled: issue no tokens, challenge the client.
        return LoginChallengeResponse(
            detail="Two-factor authentication required. "
            "Submit the 6-digit code via the totp_code field.",
        )
    _set_auth_cookie(response, access)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    body: RefreshRequest,
    response: Response,
    service: AuthService = Depends(_get_service),
):
    user, access, new_refresh = await service.refresh(body.refresh_token)
    _set_auth_cookie(response, access)
    return AuthResponse(
        access_token=access,
        refresh_token=new_refresh,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.post("/logout")
async def logout(response: Response):
    """Clear the auth cookie.

    The client should also discard the Bearer token from memory.
    """
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="strict",
    )
    return {"detail": "Logged out"}


@router.put("/password")
async def change_password(
    body: ChangePassword,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    await service.change_password(user.email, body.old_password, body.new_password)
    await service.session.commit()
    return {"detail": "Password changed successfully"}


@router.post("/forgot-password")
async def forgot_password(
    body: ForgotPasswordRequest,
    service: AuthService = Depends(_get_service),
    email_service: EmailService = Depends(_get_email_service),
):
    """Request a password-reset token.

    Always returns 200 to avoid leaking which emails exist.
    The reset token is sent via email (not returned in API response).
    """
    token = await service.create_reset_token(body.email)
    if token:
        result = await service.session.execute(
            select(User).where(User.reset_token == token)
        )
        user = result.scalar_one_or_none()
        if user:
            try:
                await email_service.send_password_reset(
                    to=user.email,
                    name=user.name or "User",
                    reset_token=token,
                )
                logger.info("Password-reset email sent to %s", user.email)
            except Exception as exc:
                logger.warning("Failed to send password-reset email to %s: %s", user.email, exc)
    await service.session.commit()
    return {"detail": "If the email exists, a reset link has been sent"}


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordRequest,
    service: AuthService = Depends(_get_service),
):
    await service.reset_password(body.token, body.new_password)
    await service.session.commit()
    return {"detail": "Password reset successfully"}


# ── GDPR endpoints ──────────────────────────────────────────────────────────────

@router.post("/export", response_model=DataExportResponse)
async def export_user_data(
    body: DataExportRequest,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    """Export all user data (GDPR Article 15 - Right of Access).

    Returns a complete JSON export of all data associated with the authenticated user.
    """
    export_data = await service.export_user_data(user)
    return DataExportResponse(**export_data)


@router.delete("/account", response_model=DataDeleteResponse)
async def delete_user_account(
    body: DataDeleteRequest,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    """Delete all user data (GDPR Article 17 - Right to Erasure).

    Permanently deletes the user account and all associated data.
    Requires password confirmation for security.
    """
    result = await service.delete_user_data(user, body.password)
    await service.session.commit()
    return DataDeleteResponse(**result)


# ── 2FA TOTP endpoints ────────────────────────────────────────────────────────

@router.post("/2fa/setup", response_model=TwoFASetupResponse)
async def setup_2fa(
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    """Generate a TOTP secret and provisioning URI for 2FA setup."""
    secret, provisioning_uri = await service.setup_2fa(user)
    await service.session.commit()
    return TwoFASetupResponse(secret=secret, provisioning_uri=provisioning_uri)


@router.post("/2fa/verify", response_model=TwoFAVerifyResponse)
async def verify_2fa_setup(
    body: TwoFAVerifyRequest,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    """Verify a TOTP code to confirm and enable 2FA."""
    await service.verify_2fa_setup(user, body.code)
    await service.session.commit()
    return TwoFAVerifyResponse(two_fa_enabled=True, detail="2FA enabled successfully")


@router.post("/2fa/disable")
async def disable_2fa(
    body: TwoFADisableRequest,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(_get_service),
):
    """Disable 2FA (requires password re-authentication)."""
    await service.disable_2fa(user, body.password)
    await service.session.commit()
    return {"detail": "2FA disabled"}
