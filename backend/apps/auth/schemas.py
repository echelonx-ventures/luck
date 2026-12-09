"""Pydantic schemas for the auth app."""

import re
from datetime import datetime

from core.xss import sanitize_plain_text
from pydantic import BaseModel, Field, field_validator

# Minimal email regex to avoid the email-validator dependency
EMAIL_RE = re.compile(r"^[^@]+@[^@]+\.[^@]+$")


class UserCreate(BaseModel):
    email: str
    name: str
    password: str = Field(..., min_length=12)
    role: str = "user"

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        if not EMAIL_RE.match(v):
            raise ValueError("Invalid email address")
        return v

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Sanitize name to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str, info) -> str:
        # We can't do async validation here easily, so we'll do basic checks
        # Full validation (including breach check) happens in the service layer
        from core.config import settings
        min_length = getattr(settings, 'password_min_length', 12)
        if len(v) < min_length:
            raise ValueError(f"Password must be at least {min_length} characters long")
        return v


class UserLogin(BaseModel):
    email: str
    password: str
    # Optional TOTP code, required when the account has 2FA enabled.
    totp_code: str | None = Field(
        default=None, min_length=6, max_length=6, description="6-digit TOTP code"
    )

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        if not EMAIL_RE.match(v):
            raise ValueError("Invalid email address")
        return v


class ChangePassword(BaseModel):
    old_password: str = Field(..., min_length=12)
    new_password: str = Field(..., min_length=12)

    @field_validator("new_password")
    @classmethod
    def check_new_password_strength(cls, v: str) -> str:
        from core.config import settings
        min_length = getattr(settings, 'password_min_length', 12)
        if len(v) < min_length:
            raise ValueError(f"Password must be at least {min_length} characters long")
        return v


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    tenant_id: int | None = None
    two_fa_enabled: bool = False
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class LoginChallengeResponse(BaseModel):
    """Returned instead of tokens when the account has 2FA enabled.

    The client must POST /auth/login again with ``totp_code`` to receive
    the tokens. No access or refresh token is ever issued at this stage.
    """
    two_factor_required: bool = True
    detail: str


class RegisterResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        if not EMAIL_RE.match(v):
            raise ValueError("Invalid email address")
        return v


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1, description="Password reset token")
    new_password: str = Field(
        ...,
        min_length=12,
        description="New password (minimum 12 characters)"
    )


# ── GDPR ────────────────────────────────────────────────────────────────────────

class DataExportRequest(BaseModel):
    """Request to export all user data (GDPR Article 15)."""
    # No additional fields needed - uses authenticated user


class DataExportResponse(BaseModel):
    """Response containing all user data for export."""

    user: dict
    birth_charts: list[dict] = []
    dasha_periods: list[dict] = []
    transit_readings: list[dict] = []
    yoga_readings: list[dict] = []
    notifications: list[dict] = []
    refresh_tokens: list[dict] = []
    exported_at: datetime


class DataDeleteRequest(BaseModel):
    """Request to delete all user data (GDPR Article 17 - Right to Erasure).

    Requires password confirmation for security.
    """
    password: str = Field(..., min_length=1, description="Current password for confirmation")


class DataDeleteResponse(BaseModel):
    """Response confirming data deletion."""

    detail: str
    deleted_user_id: int
    deleted_at: datetime


# ── 2FA TOTP ──────────────────────────────────────────────────────────────────

class TwoFASetupResponse(BaseModel):
    """Response for 2FA setup — contains the secret and provisioning URI."""
    secret: str
    provisioning_uri: str


class TwoFAVerifyRequest(BaseModel):
    """Request to verify a TOTP code during setup."""
    code: str = Field(..., min_length=6, max_length=6, description="6-digit TOTP code")


class TwoFAVerifyResponse(BaseModel):
    """Response after successful 2FA verification."""
    two_fa_enabled: bool
    detail: str


class TwoFADisableRequest(BaseModel):
    """Request to disable 2FA — requires password confirmation."""
    password: str = Field(..., min_length=1, description="Current password for confirmation")
