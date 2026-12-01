"""FastAPI dependencies for auth (current user from JWT)."""

import logging
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import decode_token

from .models import User

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    """Extract and validate the current user from the Bearer JWT."""

    if not token:
        raise HTTPException(status_code=401, detail="Missing token")

    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")

    email: str | None = payload.get("sub")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    """Guard: the current user must have role *admin*."""

    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def requires_permission(*needed: str):
    """Factory: return a dependency that checks the JWT *permissions* claim.

    Usage::

        @router.get("/things")
        async def list_things(_ = Depends(requires_permission("things:read"))):
            ...
    """

    async def _check(
        token: Optional[str] = Depends(oauth2_scheme),
        session: AsyncSession = Depends(get_db),
    ) -> User:
        if not token:
            raise HTTPException(status_code=401, detail="Missing token")

        try:
            payload = decode_token(token)
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid token")

        permissions: list[str] = payload.get("permissions") or []
        permissions_set = set(permissions)

        for perm in needed:
            if perm not in permissions_set:
                raise HTTPException(
                    status_code=403,
                    detail=f"Missing required permission: {perm}",
                )

        email: str | None = payload.get("sub")
        if not email:
            raise HTTPException(status_code=401, detail="Invalid token payload")

        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Account is disabled")

        return user

    return _check
