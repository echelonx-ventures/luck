"""Pydantic schemas for RBAC."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from core.xss import sanitize_plain_text


# ---------------------------------------------------------------------------
# Role schemas
# ---------------------------------------------------------------------------
class RoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Sanitize name to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class RoleUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=50)
    description: str | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str | None) -> str | None:
        """Sanitize name to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class PermissionRef(BaseModel):
    """A single permission referenced by a role."""
    id: str
    name: str
    description: str | None = None

    model_config = {"from_attributes": True}


class RoleResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    is_system: bool
    is_active: bool
    permissions: list[PermissionRef] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Permission schemas
# ---------------------------------------------------------------------------
class PermissionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Sanitize name to prevent XSS."""
        return sanitize_plain_text(v)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class RoleRef(BaseModel):
    """A single role referenced by a permission."""
    id: str
    name: str

    model_config = {"from_attributes": True}


class PermissionResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    roles: list[RoleRef] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Assignment request schemas
# ---------------------------------------------------------------------------
class AssignPermissionRequest(BaseModel):
    role_id: str
    permission_id: str


class RemovePermissionRequest(BaseModel):
    role_id: str
    permission_id: str
