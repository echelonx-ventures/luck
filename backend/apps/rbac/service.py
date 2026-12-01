"""RBAC service — business logic for roles and permissions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.models import User
from core.errors import AppError, ConflictError, ForbiddenError, NotFoundError

from .models import Permission, Role, role_permissions


# ---------------------------------------------------------------------------
# Well-known permission names
# ---------------------------------------------------------------------------
DEFAULT_PERMISSIONS = [
    "user:read",
    "user:write",
    "tenant:read",
    "tenant:write",
    "settings:read",
    "settings:write",
    "chart:read",
    "chart:write",
    "dasha:read",
    "transit:read",
    "yoga:read",
    "report:read",
    "report:write",
    "billing:read",
    "billing:write",
    "campaign:read",
    "campaign:write",
]

# Permission sets per default role
ROLE_PERMISSION_MAP: dict[str, List[str]] = {
    "admin": list(DEFAULT_PERMISSIONS),  # all permissions
    "user": [
        "tenant:read",
        "settings:read",
        "user:read",
        "chart:read",
        "dasha:read",
        "transit:read",
        "yoga:read",
        "report:read",
    ],
    "astrologer": [
        "tenant:read",
        "settings:read",
        "user:read",
        "user:write",
        "chart:read",
        "chart:write",
        "dasha:read",
        "transit:read",
        "yoga:read",
        "report:read",
        "report:write",
    ],
    "support": [
        "tenant:read",
        "settings:read",
        "user:read",
        "user:write",
        "chart:read",
        "report:read",
        "billing:read",
    ],
}


# ---------------------------------------------------------------------------
# Default role / permission seeding
# ---------------------------------------------------------------------------
async def create_default_roles(db: AsyncSession) -> None:
    """Create the four system roles and all default permissions (idempotent)."""
    # -- Create all permission records -----------------------------------
    perm_map: dict[str, Permission] = {}
    for name in DEFAULT_PERMISSIONS:
        stmt = select(Permission).where(Permission.name == name)
        result = await db.execute(stmt)
        perm = result.scalar_one_or_none()
        if perm is None:
            perm = Permission(name=name)
            db.add(perm)
        perm_map[name] = perm

    await db.flush()

    # -- Create each default role and attach permissions ----------------
    for role_name, perm_names in ROLE_PERMISSION_MAP.items():
        stmt = select(Role).where(Role.name == role_name)
        result = await db.execute(stmt)
        role = result.scalar_one_or_none()
        if role is None:
            role = Role(name=role_name, is_system=True, description=f"System {role_name} role")
            db.add(role)
            await db.flush()

            # Use SQL-level INSERT instead of lazy-loading role.permissions
            for perm_name in perm_names:
                perm = perm_map.get(perm_name)
                if perm:
                    stmt = select(role_permissions).where(
                        role_permissions.c.role_id == role.id,
                        role_permissions.c.permission_id == perm.id,
                    )
                    existing = (await db.execute(stmt)).first()
                    if existing is None:
                        await db.execute(
                            role_permissions.insert().values(
                                role_id=role.id, permission_id=perm.id
                            )
                        )

    await db.commit()


# ---------------------------------------------------------------------------
# Role CRUD
# ---------------------------------------------------------------------------
async def get_role(db: AsyncSession, role_id: str) -> Role:
    stmt = select(Role).where(Role.id == uuid.UUID(role_id))
    result = await db.execute(stmt)
    role = result.scalar_one_or_none()
    if role is None:
        raise NotFoundError(f"Role {role_id} not found")
    return role


async def list_roles(db: AsyncSession) -> List[Role]:
    stmt = select(Role).order_by(Role.name)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_role(db: AsyncSession, name: str, description: Optional[str] = None) -> Role:
    # Check uniqueness
    stmt = select(Role).where(Role.name == name)
    result = await db.execute(stmt)
    if result.scalar_one_or_none() is not None:
        raise ConflictError(f"Role '{name}' already exists")

    role = Role(name=name, description=description, is_active=True)
    db.add(role)
    await db.flush()
    return role


async def update_role(
    db: AsyncSession, role_id: str, *, name: Optional[str] = None, description: Optional[str] = None, is_active: Optional[bool] = None
) -> Role:
    role = await get_role(db, role_id)

    if name is not None:
        # Check uniqueness against other roles
        stmt = select(Role).where(Role.name == name, Role.id != role.id)
        result = await db.execute(stmt)
        if result.scalar_one_or_none() is not None:
            raise ConflictError(f"Role '{name}' already exists")
        role.name = name

    if description is not None:
        role.description = description

    if is_active is not None:
        role.is_active = is_active

    role.updated_at = datetime.now(timezone.utc)
    return role


async def delete_role(db: AsyncSession, role_id: str) -> None:
    role = await get_role(db, role_id)
    if role.is_system:
        raise AppError("System roles cannot be deleted", code="protected_role", status_code=403)
    # Soft delete
    role.is_active = False
    role.updated_at = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Permission CRUD
# ---------------------------------------------------------------------------
async def get_permission(db: AsyncSession, perm_id: str) -> Permission:
    stmt = select(Permission).where(Permission.id == uuid.UUID(perm_id))
    result = await db.execute(stmt)
    perm = result.scalar_one_or_none()
    if perm is None:
        raise NotFoundError(f"Permission {perm_id} not found")
    return perm


async def list_permissions(db: AsyncSession) -> List[Permission]:
    stmt = select(Permission).order_by(Permission.name)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_permission(db: AsyncSession, name: str, description: Optional[str] = None) -> Permission:
    stmt = select(Permission).where(Permission.name == name)
    result = await db.execute(stmt)
    if result.scalar_one_or_none() is not None:
        raise ConflictError(f"Permission '{name}' already exists")

    perm = Permission(name=name, description=description)
    db.add(perm)
    await db.flush()
    return perm


# ---------------------------------------------------------------------------
# Permission assignment
# ---------------------------------------------------------------------------
async def assign_permission(db: AsyncSession, role_id: str, permission_id: str) -> None:
    role = await get_role(db, role_id)
    perm = await get_permission(db, permission_id)

    if perm in role.permissions:
        raise ConflictError("Permission already assigned to this role")

    role.permissions.append(perm)


async def remove_permission(db: AsyncSession, role_id: str, permission_id: str) -> None:
    role = await get_role(db, role_id)
    perm = await get_permission(db, permission_id)

    if perm not in role.permissions:
        raise NotFoundError("Permission not found for this role")

    role.permissions.remove(perm)


# ---------------------------------------------------------------------------
# User permission helpers
# ---------------------------------------------------------------------------
async def get_user_permissions(db: AsyncSession, user_id: int) -> List[Permission]:
    """Return all permissions for a user's role (by role name string)."""
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise NotFoundError(f"User {user_id} not found")

    role_name = getattr(user, "role", None)
    if role_name is None:
        return []

    stmt = select(Role).where(Role.name == role_name)
    result = await db.execute(stmt)
    role = result.scalar_one_or_none()
    if role is None:
        return []

    return role.permissions


async def check_permission(db: AsyncSession, user_id: int, permission_name: str) -> bool:
    """Return True if the user's role grants *permission_name*."""
    perms = await get_user_permissions(db, user_id)
    return any(p.name == permission_name for p in perms)


async def get_current_user_permissions(db: AsyncSession, user_id: int) -> List[str]:
    """Return permission names for the current user (for /me/permissions)."""
    perms = await get_user_permissions(db, user_id)
    return [p.name for p in perms]
