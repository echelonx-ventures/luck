"""Dependency providers for the tenant app."""
from fastapi import Depends

from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from .service import TenantService


async def get_tenant_service(
    session: AsyncSession = Depends(get_db),
) -> TenantService:
    return TenantService(session)
