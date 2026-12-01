"""Pydantic schemas for RBAC."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Role schemas
# ---------------------------------------------------------------------------
class RoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class PermissionRef(BaseModel):
    """A single permission referenced by a role."""
    id: str
    name: str
    description: Optional[str] = None

    model_config = {"from_attributes": True}


class RoleResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    is_system: bool
    is_active: bool
    permissions: List[PermissionRef] = []

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Permission schemas
# ---------------------------------------------------------------------------
class PermissionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class RoleRef(BaseModel):
    """A single role referenced by a permission."""
    id: str
    name: str

    model_config = {"from_attributes": True}


class PermissionResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    roles: List[RoleRef] = []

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
