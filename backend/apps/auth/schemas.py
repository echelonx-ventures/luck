"""Pydantic schemas for the auth app."""

import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from core.password_strength import validate_password
from core.xss import sanitize_plain_text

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
    tenant_id: Optional[int] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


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
    token: str
    new_password: str = Field(..., min_length=8)
