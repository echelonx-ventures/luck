"""Admin endpoints for platform settings and provider configuration."""

from __future__ import annotations

from datetime import datetime

from apps.auth.dependencies import get_current_user, requires_permission
from apps.settings.models import AuditLog, SettingCategory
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
)
from apps.settings.providers import (
    setting_key as provider_setting_key,
)
from apps.settings.schemas import (
    AuditChainVerificationResponse,
    AuditLogListResponse,
    AuditLogResponse,
    ConsentConfigResponse,
    ConsentRecordCreate,
    ConsentRecordListResponse,
    ConsentRecordResponse,
    EffectiveSettingsResponse,
    PurgeLogListResponse,
    PurgeLogResponse,
    PurgeTriggerRequest,
    RetentionPolicyCreate,
    RetentionPolicyListResponse,
    RetentionPolicyResponse,
    RetentionPolicyUpdate,
    SettingCreate,
    SettingListResponse,
    SettingResponse,
    SettingUpdate,
)
from apps.settings.service import settings_service
from core.database import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
            from core.smtp import SMTPSettings, SMTPTransport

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


# ── Audit Log with Hash Chain endpoints (must come before generic {key} routes) ──

@router.get(
    "/audit",
    response_model=AuditLogListResponse,
    dependencies=[Depends(requires_permission("audit:read"))],
    summary="List audit log entries",
)
async def list_audit_logs(
    tenant_id: int | None = Query(None, description="Filter by tenant ID"),
    user_id: int | None = Query(None, description="Filter by user ID"),
    action: str | None = Query(None, description="Filter by action"),
    resource_type: str | None = Query(None, description="Filter by resource type"),
    start_date: datetime | None = Query(None, description="Filter by start date (ISO format)"),
    end_date: datetime | None = Query(None, description="Filter by end date (ISO format)"),
    limit: int = Query(100, ge=1, le=1000, description="Max results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: AsyncSession = Depends(get_db),
) -> AuditLogListResponse:
    """List audit log entries with optional filters."""
    from sqlalchemy import and_

    query = select(AuditLog).order_by(AuditLog.id.desc()).offset(offset).limit(limit)
    conditions = []
    if tenant_id is not None:
        conditions.append(AuditLog.tenant_id == tenant_id)
    if user_id is not None:
        conditions.append(AuditLog.user_id == user_id)
    if action is not None:
        conditions.append(AuditLog.action == action)
    if resource_type is not None:
        conditions.append(AuditLog.resource_type == resource_type)
    if start_date is not None:
        conditions.append(AuditLog.created_at >= start_date)
    if end_date is not None:
        conditions.append(AuditLog.created_at <= end_date)
    if conditions:
        query = query.where(and_(*conditions))

    result = await db.execute(query)
    logs = result.scalars().all()

    # Get total count
    count_query = select(func.count(AuditLog.id))
    if conditions:
        count_query = count_query.where(and_(*conditions))
    count_result = await db.execute(count_query)
    total = count_result.scalar_one()

    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(l) for l in logs],
        total=total,
    )


@router.get(
    "/audit/verify",
    response_model=AuditChainVerificationResponse,
    dependencies=[Depends(requires_permission("audit:read"))],
    summary="Verify audit log hash chain integrity",
)
async def verify_audit_chain(
    tenant_id: int | None = Query(None, description="Verify chain for specific tenant"),
    start_id: int | None = Query(None, description="Verify from specific entry ID"),
    db: AsyncSession = Depends(get_db),
) -> AuditChainVerificationResponse:
    """Verify the integrity of the audit log hash chain.

    Returns verification results including any broken links in the chain.
    """
    result = await settings_service.verify_audit_chain(db, tenant_id=tenant_id, start_id=start_id)
    result["chain_intact"] = result["broken"] == 0
    return AuditChainVerificationResponse(**result)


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
    for key, _ in flat.items():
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


# ── Data Retention Policy endpoints ──────────────────────────────────────────

@router.get(
    "/retention",
    response_model=RetentionPolicyListResponse,
    dependencies=[Depends(requires_permission("settings:read"))],
    summary="List all data retention policies",
)
async def list_retention_policies(
    tenant_id: int | None = Query(None, description="Filter by tenant ID"),
    target: str | None = Query(None, description="Filter by target type"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    db: AsyncSession = Depends(get_db),
) -> RetentionPolicyListResponse:
    """List all data retention policies with optional filters."""
    target_enum = None
    if target:
        try:
            from apps.settings.models import DataRetentionTarget
            target_enum = DataRetentionTarget(target)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid target: {target}") from exc

    policies = await settings_service.list_retention_policies(
        db, tenant_id=tenant_id, target=target_enum, is_active=is_active
    )
    return RetentionPolicyListResponse(
        items=[RetentionPolicyResponse.model_validate(p) for p in policies],
        total=len(policies),
    )


@router.post(
    "/retention",
    response_model=RetentionPolicyResponse,
    status_code=201,
    dependencies=[Depends(requires_permission("settings:write"))],
    summary="Create a data retention policy",
)
async def create_retention_policy(
    body: RetentionPolicyCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
) -> RetentionPolicyResponse:
    """Create a new data retention policy."""
    policy = await settings_service.create_retention_policy(
        db,
        tenant_id=body.tenant_id,
        target=body.target,
        retention_days=body.retention_days,
        is_active=body.is_active,
    )
    await settings_service.log_audit(
        db, user_id=current_user.id, action="create_retention_policy",
        resource_type="data_retention_policy", resource_id=str(policy.id),
        details=f"Created retention policy for {body.target.value} ({body.retention_days} days)",
        ip_address=request.client.host if request.client else None,
    )
    return RetentionPolicyResponse.model_validate(policy)


@router.get(
    "/retention/{policy_id}",
    response_model=RetentionPolicyResponse,
    dependencies=[Depends(requires_permission("settings:read"))],
    summary="Get a retention policy by ID",
)
async def get_retention_policy(
    policy_id: int,
    db: AsyncSession = Depends(get_db),
) -> RetentionPolicyResponse:
    """Get a single retention policy by ID."""
    policy = await settings_service.get_retention_policy(db, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Retention policy not found")
    return RetentionPolicyResponse.model_validate(policy)


@router.patch(
    "/retention/{policy_id}",
    response_model=RetentionPolicyResponse,
    dependencies=[Depends(requires_permission("settings:write"))],
    summary="Update a retention policy",
)
async def update_retention_policy(
    policy_id: int,
    body: RetentionPolicyUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
) -> RetentionPolicyResponse:
    """Update a retention policy."""
    policy = await settings_service.update_retention_policy(
        db, policy_id, retention_days=body.retention_days, is_active=body.is_active
    )
    if not policy:
        raise HTTPException(status_code=404, detail="Retention policy not found")
    await settings_service.log_audit(
        db, user_id=current_user.id, action="update_retention_policy",
        resource_type="data_retention_policy", resource_id=str(policy_id),
        details=f"Updated retention policy {policy_id}",
        ip_address=request.client.host if request.client else None,
    )
    return RetentionPolicyResponse.model_validate(policy)


@router.delete(
    "/retention/{policy_id}",
    dependencies=[Depends(requires_permission("settings:write"))],
    summary="Delete a retention policy",
)
async def delete_retention_policy(
    policy_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """Delete a retention policy."""
    success = await settings_service.delete_retention_policy(db, policy_id)
    if not success:
        raise HTTPException(status_code=404, detail="Retention policy not found")
    await settings_service.log_audit(
        db, user_id=current_user.id, action="delete_retention_policy",
        resource_type="data_retention_policy", resource_id=str(policy_id),
        details=f"Deleted retention policy {policy_id}",
        ip_address=request.client.host if request.client else None,
    )
    return {"detail": "Retention policy deleted"}


# ── Purge endpoints ──────────────────────────────────────────────────────────

@router.get(
    "/purge/logs",
    response_model=PurgeLogListResponse,
    dependencies=[Depends(requires_permission("settings:read"))],
    summary="List purge operation logs",
)
async def list_purge_logs(
    tenant_id: int | None = Query(None, description="Filter by tenant ID"),
    target: str | None = Query(None, description="Filter by target type"),
    limit: int = Query(100, ge=1, le=1000, description="Max results"),
    db: AsyncSession = Depends(get_db),
) -> PurgeLogListResponse:
    """List purge operation logs with optional filters."""
    target_enum = None
    if target:
        try:
            from apps.settings.models import DataRetentionTarget
            target_enum = DataRetentionTarget(target)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid target: {target}") from exc

    logs = await settings_service.list_purge_logs(db, tenant_id=tenant_id, target=target_enum, limit=limit)
    return PurgeLogListResponse(
        items=[PurgeLogResponse.model_validate(l) for l in logs],
        total=len(logs),
    )


@router.post(
    "/purge",
    dependencies=[Depends(requires_permission("settings:write"))],
    summary="Manually trigger data purge",
)
async def trigger_purge(
    body: PurgeTriggerRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
):
    """Manually trigger data purge for active policies."""
    target_enum = None
    if body.target:
        try:
            from apps.settings.models import DataRetentionTarget
            target_enum = DataRetentionTarget(body.target)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid target: {body.target}") from exc

    result = await settings_service.run_purge(
        db, target=target_enum, tenant_id=body.tenant_id
    )
    await settings_service.log_audit(
        db, user_id=current_user.id, action="trigger_purge",
        resource_type="purge_operation", resource_id=None,
        details=f"Manual purge triggered: {result['total_deleted']} records deleted",
        ip_address=request.client.host if request.client else None,
    )
    return result


# ── Consent Management endpoints ──────────────────────────────────────────────

@router.get(
    "/consent/config",
    response_model=ConsentConfigResponse,
    dependencies=[Depends(requires_permission("settings:read"))],
    summary="Get consent configuration",
)
async def get_consent_config() -> ConsentConfigResponse:
    """Get consent configuration (required/optional types, version, policy URL)."""
    config = await settings_service.get_consent_config()
    return ConsentConfigResponse(**config)


@router.get(
    "/consent/me",
    response_model=ConsentRecordListResponse,
    summary="Get current user's consent records",
)
async def get_my_consents(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
) -> ConsentRecordListResponse:
    """Get all consent records for the current user."""
    # Use user's tenant_id from user model
    tenant_id = current_user.tenant_id

    consents = await settings_service.get_user_consents(db, current_user.id, tenant_id)
    return ConsentRecordListResponse(
        items=[ConsentRecordResponse.model_validate(c) for c in consents],
        total=len(consents),
    )


@router.post(
    "/consent/me",
    response_model=ConsentRecordResponse,
    status_code=201,
    summary="Record or update user consent",
)
async def record_my_consent(
    body: ConsentRecordCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user),
) -> ConsentRecordResponse:
    """Record or update the current user's consent for a specific type."""
    tenant_id = current_user.tenant_id
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")

    consent = await settings_service.upsert_consent(
        db,
        user_id=current_user.id,
        consent_type=body.consent_type,
        status=body.status,
        version=body.version,
        tenant_id=tenant_id,
        ip_address=body.ip_address or ip_address,
        user_agent=body.user_agent or user_agent,
    )
    return ConsentRecordResponse.model_validate(consent)


@router.get(
    "/consent/users/{user_id}",
    response_model=ConsentRecordListResponse,
    dependencies=[Depends(requires_permission("users:read"))],
    summary="Get consent records for a specific user (admin)",
)
async def get_user_consents_admin(
    user_id: int,
    db: AsyncSession = Depends(get_db),
) -> ConsentRecordListResponse:
    """Get all consent records for a specific user (admin endpoint)."""
    consents = await settings_service.get_user_consents(db, user_id)
    return ConsentRecordListResponse(
        items=[ConsentRecordResponse.model_validate(c) for c in consents],
        total=len(consents),
    )
