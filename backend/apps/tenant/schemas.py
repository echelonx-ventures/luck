"""Pydantic schemas for the tenant app."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


class TenantBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")
    domain: str | None = Field(None, max_length=255)
    plan: str = Field(default="free", pattern=r"^(free|pro|enterprise)$")
    features: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Sanitize name to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("domain")
    @classmethod
    def sanitize_domain(cls, v: str | None) -> str | None:
        """Sanitize domain to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class TenantCreate(TenantBase):
    pass


class TenantUpdate(BaseModel):
    name: str | None = Field(None, max_length=255)
    domain: str | None = Field(None, max_length=255)
    plan: str | None = Field(None, pattern=r"^(free|pro|enterprise)$")
    features: list[str] | None = None
    is_active: bool | None = None
    settings: dict[str, Any] | None = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str | None) -> str | None:
        """Sanitize name to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("domain")
    @classmethod
    def sanitize_domain(cls, v: str | None) -> str | None:
        """Sanitize domain to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class TenantOut(TenantBase):
    id: int
    is_active: bool = True
    settings: dict[str, Any] | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class TenantList(BaseModel):
    items: list[TenantOut]
    total: int
