"""RBAC dependency for FastAPI — permission checking."""

from __future__ import annotations

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db
from core.security import hash_password as get_password_hash

from .service import check_permission


def require_permission(permission_name: str):
    """FastAPI dependency: raises 403 if the current user lacks *permission_name*."""

    async def _check(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> User:
        has_perm = await check_permission(db, user.id, permission_name)
        if not has_perm:
            raise HTTPException(
                status_code=403,
                detail=f"Missing permission: {permission_name}",
            )
        return user

    return _check
