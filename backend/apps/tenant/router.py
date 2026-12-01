"""Tenant router — CRUD endpoints for managing tenants."""
import logging

from fastapi import APIRouter, Depends, Query

from sqlalchemy.ext.asyncio import AsyncSession

from core.database import async_session
from core.errors import NotFoundError
from apps.auth.dependencies import requires_permission
from .dependencies import get_tenant_service
from .schemas import TenantCreate, TenantList, TenantOut, TenantUpdate
from .service import TenantService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.post("", response_model=TenantOut)
async def create_tenant(
    body: TenantCreate,
    service: TenantService = Depends(get_tenant_service),
    _ = Depends(requires_permission("tenant:write")),
):
    tenant = await service.create(**body.model_dump())
    await service.session.commit()
    return TenantOut.model_validate(tenant)


@router.get("", response_model=TenantList)
async def list_tenants(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    service: TenantService = Depends(get_tenant_service),
    _ = Depends(requires_permission("tenant:read")),
):
    tenants, total = await service.list_tenants(skip=skip, limit=limit)
    return TenantList(
        items=[TenantOut.model_validate(t) for t in tenants],
        total=total,
    )


@router.get("/{slug}", response_model=TenantOut)
async def get_tenant(
    slug: str,
    service: TenantService = Depends(get_tenant_service),
    _ = Depends(requires_permission("tenant:read")),
):
    tenant = await service.get_by_slug(slug)
    if not tenant:
        raise NotFoundError(f"Tenant '{slug}' not found")
    return TenantOut.model_validate(tenant)


@router.patch("/{slug}", response_model=TenantOut)
async def update_tenant(
    slug: str,
    body: TenantUpdate,
    service: TenantService = Depends(get_tenant_service),
    _ = Depends(requires_permission("tenant:write")),
):
    tenant = await service.update(slug, **body.model_dump(exclude_unset=True))
    await service.session.commit()
    return TenantOut.model_validate(tenant)
