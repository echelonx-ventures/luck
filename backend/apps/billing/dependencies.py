"""Dependency providers for the billing app."""
from core.database import get_db
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .service import StripeBillingService


async def get_billing_service(
    session: AsyncSession = Depends(get_db),
) -> StripeBillingService:
    return StripeBillingService(session)
