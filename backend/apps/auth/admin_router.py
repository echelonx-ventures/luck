"""Admin router for user management — list, search, disable/enable users.

Uses RBAC permission *users:admin* (configurable via the UI's roles/permissions).
"""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db

from apps.rbac.dependencies import require_permission

from .models import User
from .schemas import UserOut

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/users", tags=["admin-users"])


class UserListResponse(BaseModel):
    """Response model for paginated user list."""
    users: list[UserOut]
    total: int
    page: int
    page_size: int


@router.get("")
async def list_users(
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    _=Depends(require_permission("users:admin")),
    db: AsyncSession = Depends(get_db),
):
    """List users with optional search, active filter, and pagination."""
    query = select(User)
    count_query = select(func.count(User.id))

    if search:
        pattern = f"%{search}%"
        query = query.where(
            User.name.ilike(pattern) | User.email.ilike(pattern)
        )
        count_query = count_query.where(
            User.name.ilike(pattern) | User.email.ilike(pattern)
        )

    if is_active is not None:
        query = query.where(User.is_active == is_active)
        count_query = count_query.where(User.is_active == is_active)

    # Total count
    result = await db.execute(count_query)
    total = result.scalar() or 0

    # Paginated list
    offset = (page - 1) * page_size
    query = query.order_by(User.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    users = result.scalars().all()

    return UserListResponse(
        users=[UserOut.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    _=Depends(require_permission("users:admin")),
    db: AsyncSession = Depends(get_db),
):
    """Get a single user by ID."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut.model_validate(user)


@router.patch("/{user_id}/toggle-active")
async def toggle_user_active(
    user_id: int,
    _=Depends(require_permission("users:admin")),
    db: AsyncSession = Depends(get_db),
):
    """Toggle a user's is_active flag (enable/disable account)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = not user.is_active
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/{user_id}/role")
async def update_user_role(
    user_id: int,
    new_role: str,
    _=Depends(require_permission("users:admin")),
    db: AsyncSession = Depends(get_db),
):
    """Update a user's role."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = new_role
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)