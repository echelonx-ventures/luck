"""Tenant business logic."""
import logging
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Tenant
from core.errors import ConflictError, NotFoundError

logger = logging.getLogger(__name__)


class TenantService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, **data) -> Tenant:
        """Create a new tenant after checking slug and domain uniqueness."""
        # Check for duplicate slug
        existing_slug = await self.session.execute(
            select(Tenant).where(Tenant.slug == data["slug"]),
        )
        if existing_slug.scalar_one_or_none():
            raise ConflictError(f"Tenant slug '{data['slug']}' already exists")

        # Check for duplicate domain
        if data.get("domain"):
            existing_domain = await self.session.execute(
                select(Tenant).where(Tenant.domain == data["domain"]),
            )
            if existing_domain.scalar_one_or_none():
                raise ConflictError(f"Domain '{data['domain']}' already exists")

        tenant = Tenant(**data)
        self.session.add(tenant)
        await self.session.flush()
        logger.info("Tenant created: %s (slug=%s)", tenant.name, tenant.slug)
        return tenant

    async def get_by_slug(self, slug: str) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.slug == slug))
        return result.scalar_one_or_none()

    async def get_by_domain(self, domain: str) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.domain == domain))
        return result.scalar_one_or_none()

    async def list_tenants(self, skip: int = 0, limit: int = 100) -> tuple[list[Tenant], int]:
        total_q = await self.session.execute(select(func.count()).select_from(Tenant))
        total = total_q.scalar_one()
        result = await self.session.execute(
            select(Tenant).order_by(Tenant.name).offset(skip).limit(limit),
        )
        tenants = result.scalars().all()
        return tenants, total

    async def update(self, slug: str, **data) -> Tenant:
        tenant = await self.get_by_slug(slug)
        if not tenant:
            raise NotFoundError(f"Tenant '{slug}' not found")

        # Check domain uniqueness if changing
        if "domain" in data and data["domain"] and data["domain"] != tenant.domain:
            existing = await self.get_by_domain(data["domain"])
            if existing:
                raise ConflictError(f"Domain '{data['domain']}' already exists")

        for key, value in data.items():
            if hasattr(tenant, key):
                setattr(tenant, key, value)
        await self.session.flush()
        logger.info("Tenant updated: %s", slug)
        return tenant

    async def deactivate(self, slug: str) -> Tenant:
        tenant = await self.get_by_slug(slug)
        if not tenant:
            raise NotFoundError(f"Tenant '{slug}' not found")
        tenant.is_active = False
        await self.session.flush()
        logger.info("Tenant deactivated: %s", slug)
        return tenant
