"""Admin endpoints for platform settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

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
    """Convert a PlatformSetting row to response, masking secrets."""
    return SettingResponse.model_validate({
        "id": s.id,
        "key": s.key,
        "value": s.value if not s.is_secret else "***",
        "category": s.category,
        "is_secret": s.is_secret,
        "description": s.description,
        "updated_at": s.updated_at,
        "created_at": s.created_at,
    })


# ── endpoints ───────────────────────────────────────────────────────────────

@router.get("", response_model=SettingListResponse)
async def list_settings(
    category: SettingCategory | None = Query(None, description="Filter by category"),
    db: AsyncSession = Depends(get_db),
) -> SettingListResponse:
    items = await settings_service.list_settings(db, category=category)
    return SettingListResponse(items=[_to_response(s) for s in items], total=len(items))


@router.get("/{key}", response_model=SettingResponse)
async def get_setting(
    key: str,
    db: AsyncSession = Depends(get_db),
) -> SettingResponse:
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")
    return _to_response(setting)


@router.post("/{key}", response_model=SettingResponse, status_code=201)
async def create_setting(
    key: str,
    body: SettingCreate,
    db: AsyncSession = Depends(get_db),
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
    return _to_response(setting)


@router.put("/{key}", response_model=SettingResponse)
async def update_setting(
    key: str,
    body: SettingUpdate,
    db: AsyncSession = Depends(get_db),
) -> SettingResponse:
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")

    new_value = body.value if body.value is not None else (
        settings_service.decrypt(setting.encrypted_value) if setting.is_secret else setting.value
    )
    new_is_secret = body.is_secret if body.is_secret is not None else setting.is_secret
    new_desc = body.description if body.description is not None else setting.description

    updated = await settings_service.upsert_setting(
        db, key=key, value=new_value, category=setting.category,
        is_secret=new_is_secret, description=new_desc,
    )
    return _to_response(updated)


@router.post("/{key}/value", response_model=SettingResponse)
async def update_setting_value(
    key: str,
    value: str = Query(..., description="New plain-text value"),
    db: AsyncSession = Depends(get_db),
) -> SettingResponse:
    """Quick-update a single setting value."""
    setting = await settings_service.get_setting(db, key)
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found")
    updated = await settings_service.upsert_setting(
        db, key=key, value=value, category=setting.category,
        is_secret=setting.is_secret, description=setting.description,
    )
    return _to_response(updated)


@router.get("/effective", response_model=EffectiveSettingsResponse)
async def effective_settings(
    db: AsyncSession = Depends(get_db),
) -> EffectiveSettingsResponse:
    """Return all effective settings as a flat dict (secrets included for admin)."""
    flat = await settings_service.get_effective_dict(db)
    categories: dict[str, list[str]] = {}
    for key, val in flat.items():
        # Determine category from default settings or existing row
        cat = "system"
        mapping = await settings_service._get_all(db)
        if key in mapping:
            cat = mapping[key].category.value
        categories.setdefault(cat, []).append(key)
    return EffectiveSettingsResponse(settings=flat, categories=categories)