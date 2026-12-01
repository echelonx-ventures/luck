"""Admin endpoints for platform settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user, requires_permission
from core.pagination import PaginatedResponse
from apps.auth.models import User
from apps.settings.models import SettingCategory
from apps.settings.schemas import (
    EffectiveSettingsResponse,
    SettingCreate,
    SettingListResponse,
    SettingResponse,
    SettingUpdate,
)
from apps.settings.service import settings_service
from core.database import get_db

router = APIRouter(prefix="/admin/settings", tags=["admin/settings"])


# ── helper ──────────────────────────────────────────────────────────────────

def _to_response(s) -> SettingResponse:
    """Convert a PlatformSetting dict or row to response, masking secrets."""
    if isinstance(s, dict):
        cat = s.get("category", "")
        if hasattr(cat, "value"):
            cat = cat.value
        is_secret = s.get("is_secret", False)
        val = "***" if is_secret else (s.get("value") or "")
        return SettingResponse.model_validate({
            "id": s["id"],
            "key": s["key"],
            "value": val,
            "category": cat,
            "is_secret": is_secret,
            "description": s.get("description") or "",
            "updated_at": s.get("updated_at"),
            "created_at": s.get("created_at"),
        })
    # ORM model object
    cat = s.category
    if hasattr(cat, "value"):
        cat = cat.value
    return SettingResponse.model_validate({
        "id": s.id,
        "key": s.key,
        "value": "***" if s.is_secret else s.value or "",
        "category": cat,
        "is_secret": s.is_secret,
        "description": s.description or "",
        "updated_at": s.updated_at,
        "created_at": s.created_at,
    })


# ── endpoints ───────────────────────────────────────────────────────────────

@router.get("", response_model=SettingListResponse, dependencies=[Depends(requires_permission("settings:read"))])
async def list_settings(
    category: SettingCategory | None = Query(None, description="Filter by category"),
    db: AsyncSession = Depends(get_db),
) -> SettingListResponse:
    items = await settings_service.list_settings(db, category=category)
    return SettingListResponse(items=[_to_response(s) for s in items], total=len(items))


@router.get("/effective", response_model=EffectiveSettingsResponse)
async def effective_settings(
    db: AsyncSession = Depends(get_db),
    _ = Depends(requires_permission("settings:read")),
) -> EffectiveSettingsResponse:
    """Return all effective settings as a flat dict (secrets included for admin)."""
    flat = await settings_service.get_effective_dict(db)
    mapping = await settings_service._get_all(db)
    categories: dict[str, list[str]] = {}
    for key, val in flat.items():
        cat = "system"
        if key in mapping:
            c = mapping[key]["category"]
            cat = c.value if not isinstance(c, str) else c
        categories.setdefault(cat, []).append(key)
    return EffectiveSettingsResponse(settings=flat, categories=categories)


@router.get("/{key}", response_model=SettingResponse)
async def get_setting(
    key: str,
    db: AsyncSession = Depends(get_db),
    _ = Depends(requires_permission("settings:read")),
) -> SettingResponse:
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")
    return _to_response(setting)


@router.post("/{key}", response_model=SettingResponse, status_code=201)
async def create_setting(
    key: str,
    body: SettingCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _ = Depends(requires_permission("settings:write")),
) -> SettingResponse:
    if body.key != key:
        raise HTTPException(status_code=400, detail="key in body must match URL key")
    existing = await settings_service.get_setting(db, key)
    if existing:
        raise HTTPException(status_code=409, detail=f"Setting '{key}' already exists")
    setting = await settings_service.upsert_setting(
        db, key=body.key, value=body.value, category=body.category,
        is_secret=body.is_secret, description=body.description,
    )
    await settings_service.log_audit(
        db, user_id=current_user.id, action="create_setting", resource_type="platform_setting",
        resource_id=body.key, details=f"Created setting '{body.key}'",
        ip_address=request.client.host if request.client else None,
    )
    return _to_response(setting)


@router.put("/{key}", response_model=SettingResponse)
async def update_setting(
    key: str,
    body: SettingUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _ = Depends(requires_permission("settings:write")),
) -> SettingResponse:
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")

    new_value = body.value if body.value is not None else (
        settings_service.decrypt(setting["encrypted_value"]) if setting["is_secret"] else setting["value"] or ""
    )
    new_is_secret = body.is_secret if body.is_secret is not None else setting["is_secret"]
    new_desc = body.description if body.description is not None else setting.get("description")

    updated = await settings_service.upsert_setting(
        db, key=key, value=new_value, category=setting["category"],
        is_secret=new_is_secret, description=new_desc,
    )
    await settings_service.log_audit(
        db, user_id=current_user.id, action="update_setting", resource_type="platform_setting",
        resource_id=key, details=f"Updated setting '{key}'",
        ip_address=request.client.host if request.client else None,
    )
    return _to_response(updated)


@router.post("/{key}/value", response_model=SettingResponse)
async def update_setting_value(
    key: str,
    request: Request,
    value: str = Query(..., description="New plain-text value"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _ = Depends(requires_permission("settings:write")),
) -> SettingResponse:
    """Quick-update a single setting value."""
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")
    updated = await settings_service.upsert_setting(
        db, key=key, value=value, category=setting["category"],
        is_secret=setting["is_secret"], description=setting.get("description"),
    )
    await settings_service.log_audit(
        db, user_id=current_user.id, action="update_setting_value", resource_type="platform_setting",
        resource_id=key, details=f"Updated value for setting '{key}'",
        ip_address=request.client.host if request.client else None,
    )
    return _to_response(updated)