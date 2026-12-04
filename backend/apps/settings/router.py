"""Admin endpoints for platform settings and provider configuration."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user, requires_permission
from apps.settings.models import SettingCategory
from apps.settings.schemas import (
    EffectiveSettingsResponse,
    SettingCreate,
    SettingListResponse,
    SettingResponse,
    SettingUpdate,
)
from apps.settings.provider_schemas import (
    ProviderConfigRequest,
    ProviderConfigResponse,
    ProviderDefinition,
    ProviderFieldSchema,
    ProviderListResponse,
)
from apps.settings.providers import (
    get_categories,
    get_provider,
    get_providers_by_category,
    setting_key as provider_setting_key,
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


# ── provider configuration endpoints (must come before generic {key} routes) ──

async def _build_provider_config_response(
    provider_key: str, db: AsyncSession
) -> ProviderConfigResponse:
    """Build a provider config response with masked secrets."""
    import sys
    print(f"[DEBUG _build_provider_config_response] provider_key={provider_key!r} type={type(provider_key)}", file=sys.stderr)
    print(f"[DEBUG _build_provider_config_response] db={db!r} type={type(db)}", file=sys.stderr)
    provider = get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_key}' not found")

    active_key = provider_setting_key(provider_key, "__active__")
    active_result = await settings_service.get_setting(db, active_key)
    active = active_result["value"] == "true" if active_result else False

    fields: dict[str, str] = {}
    for field_def in provider["fields"]:
        key = provider_setting_key(provider_key, field_def.name)
        s = await settings_service.get_setting(db, key)
        if s:
            # Decrypt if it's a secret
            if s["is_secret"]:
                value = settings_service.decrypt(s["encrypted_value"])
            else:
                value = s["value"] or settings_service.decrypt(s["encrypted_value"])
            if field_def.masked and value and len(value) > 4:
                value = "*" * (len(value) - 4) + value[-4:]
            fields[field_def.name] = value or ""
        elif field_def.default is not None and field_def.default != "":
            d = field_def.default
            fields[field_def.name] = str(d).lower() if isinstance(d, bool) else str(d)
        else:
            fields[field_def.name] = ""

    return ProviderConfigResponse(
        provider_key=provider_key,
        provider_name=provider["name"],
        active=active,
        fields=fields,
    )


@router.get("/providers", response_model=ProviderListResponse, summary="List available providers", dependencies=[Depends(requires_permission("settings:read"))])
async def list_providers(
    category: str | None = Query(None, description="Filter by category"),
) -> ProviderListResponse:
    """List all provider definitions so the UI can render config forms."""
    providers = get_providers_by_category(category)
    defs: list[ProviderDefinition] = []
    for p in providers:
        fields = []
        for f in p["fields"]:
            fields.append(
                ProviderFieldSchema(
                    name=f.name,
                    label=f.label,
                    field_type=f.field_type,
                    required=f.required,
                    default=f.default,
                    help_text=f.help_text,
                    choices=f.choices,
                    masked=f.masked,
                )
            )
        defs.append(
            ProviderDefinition(
                key=p["key"],
                name=p["name"],
                category=p["category"],
                icon=p.get("icon", ""),
                description=p.get("description", ""),
                fields=fields,
            )
        )
    cats = get_categories()
    return ProviderListResponse(providers=defs, categories=cats)


@router.get(
    "/providers/{provider_key}/config",
    response_model=ProviderConfigResponse,
    summary="Get saved config for a provider",
    dependencies=[Depends(requires_permission("settings:read"))],
)
async def get_provider_config(
    provider_key: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the current saved values for a provider's fields (secrets masked)."""
    import sys
    print(f"[DEBUG get_provider_config] provider_key={provider_key!r} type={type(provider_key)}", file=sys.stderr)
    print(f"[DEBUG get_provider_config] db={db!r} type={type(db)}", file=sys.stderr)
    provider = get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_key}' not found")
    return await _build_provider_config_response(provider_key, db)


@router.put(
    "/providers/{provider_key}/config",
    response_model=ProviderConfigResponse,
    summary="Save provider configuration",
    dependencies=[Depends(requires_permission("settings:write"))],
)
async def save_provider_config(
    provider_key: str,
    body: ProviderConfigRequest,
    db: AsyncSession = Depends(get_db),
):
    """Save field values for a provider and activate it."""
    provider = get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_key}' not found")

    provider_fields = {f.name: f for f in provider["fields"]}

    for field_name in body.fields:
        if field_name not in provider_fields:
            raise HTTPException(status_code=400, detail=f"Unknown field '{field_name}'")

    for field_def in provider["fields"]:
        if field_def.required and field_def.name not in body.fields and not field_def.default:
            raise HTTPException(status_code=400, detail=f"Required field '{field_def.name}' is missing")

    for field_name, value in body.fields.items():
        key = provider_setting_key(provider_key, field_name)
        field_def = provider_fields[field_name]
        is_secret = field_def.masked or field_def.field_type == "password"
        desc = f"Provider {provider['name']}: {field_def.label}"
        await settings_service.upsert_setting(
            session=db,
            key=key,
            value=value,
            category="provider",
            is_secret=is_secret,
            description=desc,
        )

    active_key = provider_setting_key(provider_key, "__active__")
    await settings_service.upsert_setting(
        session=db,
        key=active_key,
        value="true",
        category="provider",
        is_secret=False,
        description=f"Active flag for {provider['name']}",
    )

    for other in get_providers_by_category(provider["category"]):
        if other["key"] != provider_key:
            other_active = provider_setting_key(other["key"], "__active__")
            existing = await settings_service.get_setting(db, other_active)
            if existing:
                await settings_service.upsert_setting(
                    session=db,
                    key=other_active,
                    value="false",
                    category="provider",
                    is_secret=False,
                    description=f"Active flag for {other['name']}",
                )

    return await _build_provider_config_response(provider_key, db)


@router.patch(
    "/providers/{provider_key}/active",
    response_model=ProviderConfigResponse,
    summary="Toggle provider active status",
    dependencies=[Depends(requires_permission("settings:write"))],
)
async def toggle_provider_active(
    provider_key: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    provider = get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_key}' not found")

    new_active = body.get("active", True)
    active_key = provider_setting_key(provider_key, "__active__")
    await settings_service.upsert_setting(
        session=db,
        key=active_key,
        value=str(new_active).lower(),
        category="provider",
        is_secret=False,
        description=f"Active flag for {provider['name']}",
    )

    if new_active:
        for other in get_providers_by_category(provider["category"]):
            if other["key"] != provider_key:
                other_active = provider_setting_key(other["key"], "__active__")
                await settings_service.upsert_setting(
                    session=db,
                    key=other_active,
                    value="false",
                    category="provider",
                    is_secret=False,
                    description=f"Active flag for {other['name']}",
                )

    return await _build_provider_config_response(provider_key, db)


@router.post(
    "/providers/{provider_key}/test",
    summary="Test provider configuration",
    dependencies=[Depends(requires_permission("settings:write"))],
)
async def test_provider_config(
    provider_key: str,
    db: AsyncSession = Depends(get_db),
):
    """Test the saved configuration (send a test email for email providers)."""
    provider = get_provider(provider_key)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_key}' not found")

    if provider["category"] == "email":
        smtp_config = {}
        for field_def in provider["fields"]:
            key = provider_setting_key(provider_key, field_def.name)
            s = await settings_service.get_setting(db, key)
            if s:
                smtp_config[field_def.name] = s.decrypted_value

        if not smtp_config.get("host"):
            return {"ok": False, "message": "SMTP host is not configured"}

        try:
            from core.smtp import SMTPTransport, SMTPSettings

            tls_value = smtp_config.get("use_tls", True)
            if isinstance(tls_value, str):
                tls_value = tls_value.lower() == "true"
            ssl_value = smtp_config.get("use_ssl", False)
            if isinstance(ssl_value, str):
                ssl_value = ssl_value.lower() == "true"

            settings = SMTPSettings(
                MAIL_FROM=smtp_config.get("from_email", ""),
                MAIL_HOST=smtp_config.get("host", ""),
                MAIL_PORT=int(smtp_config.get("port", 587)),
                MAIL_USER=smtp_config.get("username", ""),
                MAIL_PASSWORD=smtp_config.get("password", ""),
                MAIL_TLS=tls_value,
                MAIL_SSL=ssl_value,
                MAIL_TIMEOUT=int(smtp_config.get("timeout", 30)),
            )

            transport = SMTPTransport(settings)
            to_email = smtp_config.get("from_email", "test@example.com")
            result = await transport.send(
                from_email=settings.MAIL_FROM or "noreply@luck.example.com",
                to_emails=[to_email],
                subject="Luck — Email Configuration Test",
                html_content="<h1>Email is working</h1><p>Your SMTP configuration is correct.</p>",
            )
            if result.ok:
                return {"ok": True, "message": f"Test email sent to {to_email}"}
            else:
                return {"ok": False, "message": f"Send failed: {result.message}"}
        except Exception as e:
            return {"ok": False, "message": str(e)}
    else:
        return {"ok": True, "message": f"Configuration for {provider['name']} appears valid"}


# ---------------------------------------------------------------------------
# Generic setting CRUD endpoints
# ---------------------------------------------------------------------------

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
    current_user = Depends(get_current_user),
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
    current_user = Depends(get_current_user),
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
    current_user = Depends(get_current_user),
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