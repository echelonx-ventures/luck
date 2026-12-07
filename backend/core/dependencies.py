"""FastAPI dependencies for settings access."""

from __future__ import annotations

from typing import Any

from apps.settings.service import settings_service
from core.database import get_db
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession


async def get_effective_settings(
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return all effective settings as a flat dict."""
    return await settings_service.get_effective_dict(db)


async def get_setting_value(
    key: str,
    db: AsyncSession = Depends(get_db),
) -> str | None:
    """Return the plaintext value of a single setting."""
    return await settings_service.get_value(db, key)
