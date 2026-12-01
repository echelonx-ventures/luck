"""Pydantic schemas for the tenant app."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TenantBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")
    domain: str | None = Field(None, max_length=255)
    plan: str = Field(default="free", pattern=r"^(free|pro|enterprise)$")
    features: list[str] = Field(default_factory=list)


class TenantCreate(TenantBase):
    pass


class TenantUpdate(BaseModel):
    name: str | None = Field(None, max_length=255)
    domain: str | None = Field(None, max_length=255)
    plan: str | None = Field(None, pattern=r"^(free|pro|enterprise)$")
    features: list[str] | None = None
    is_active: bool | None = None
    settings: dict[str, Any] | None = None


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
