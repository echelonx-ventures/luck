"""Pydantic schemas for platform settings."""

from datetime import datetime

from apps.settings.models import (
    ConsentStatus,
    ConsentType,
    DataRetentionTarget,
    SettingCategory,
)
from core.xss import sanitize_plain_text
from pydantic import BaseModel, Field, field_validator


class SettingCreate(BaseModel):
    key: str = Field(min_length=1, max_length=255)
    value: str | None = None
    category: SettingCategory
    is_secret: bool = False
    description: str | None = Field(None, max_length=500)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class SettingUpdate(BaseModel):
    value: str | None = None
    is_secret: bool | None = None
    description: str | None = Field(None, max_length=500)

    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_plain_text(v)


class SettingResponse(BaseModel):
    id: int
    key: str
    value: str | None = None
    category: SettingCategory
    is_secret: bool
    description: str | None = None
    updated_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class SettingListResponse(BaseModel):
    """Response for list endpoint — secrets are masked."""

    items: list[SettingResponse]
    total: int


class EffectiveSettingsResponse(BaseModel):
    """Flattened key→value dict of all effective settings."""

    settings: dict[str, str] = {}
    categories: dict[str, list[str]] = {}


# ── Data Retention Policies ────────────────────────────────────────────────

class RetentionPolicyCreate(BaseModel):
    """Create a data retention policy."""

    tenant_id: int | None = Field(None, description="Optional tenant ID (null = global policy)")
    target: DataRetentionTarget
    retention_days: int = Field(..., ge=1, le=3650, description="Days to retain data (1-3650)")
    is_active: bool = True


class RetentionPolicyUpdate(BaseModel):
    """Update a data retention policy."""

    retention_days: int | None = Field(None, ge=1, le=3650)
    is_active: bool | None = None


class RetentionPolicyResponse(BaseModel):
    """Response for a retention policy."""

    id: int
    tenant_id: int | None = None
    target: DataRetentionTarget
    retention_days: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RetentionPolicyListResponse(BaseModel):
    """List of retention policies."""

    items: list[RetentionPolicyResponse]
    total: int


# ── Purge Logs ─────────────────────────────────────────────────────────────

class PurgeLogResponse(BaseModel):
    """Response for a purge log entry."""

    id: int
    tenant_id: int | None = None
    target: DataRetentionTarget
    policy_id: int | None = None
    records_deleted: int
    started_at: datetime
    completed_at: datetime | None = None
    status: str
    error_message: str | None = None

    model_config = {"from_attributes": True}


class PurgeLogListResponse(BaseModel):
    """List of purge log entries."""

    items: list[PurgeLogResponse]
    total: int


# ── Purge Trigger ──────────────────────────────────────────────────────────

class PurgeTriggerRequest(BaseModel):
    """Request to manually trigger a purge."""

    target: DataRetentionTarget | None = Field(None, description="Specific target to purge (null = all)")
    tenant_id: int | None = Field(None, description="Specific tenant (null = all active policies)")


# ── Audit Log with Hash Chain ────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    """Response for an audit log entry with hash chain fields."""

    id: int
    tenant_id: int | None = None
    user_id: int | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    details: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime
    previous_hash: str | None = None
    current_hash: str | None = None

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    """List of audit log entries."""

    items: list[AuditLogResponse]
    total: int


class AuditChainVerificationResponse(BaseModel):
    """Response for audit chain verification."""

    total_entries: int
    verified: int
    broken: int
    first_broken_id: int | None = None
    details: list[dict] = []
    chain_intact: bool


# ── Consent Management ──────────────────────────────────────────────────────

class ConsentRecordCreate(BaseModel):
    """Create or update a user's consent for a specific type."""

    consent_type: ConsentType
    status: ConsentStatus
    version: str = Field(..., min_length=1, max_length=50)
    ip_address: str | None = Field(None, max_length=45)
    user_agent: str | None = Field(None, max_length=1024)


class ConsentRecordResponse(BaseModel):
    """Response for a user consent record."""

    id: int
    user_id: int
    tenant_id: int | None = None
    consent_type: ConsentType
    status: ConsentStatus
    version: str
    ip_address: str | None = None
    user_agent: str | None = None
    decided_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConsentRecordListResponse(BaseModel):
    """List of user consent records."""

    items: list[ConsentRecordResponse]
    total: int


class ConsentConfigResponse(BaseModel):
    """Response for consent configuration (what consent types are required)."""

    required_consents: list[ConsentType] = [ConsentType.necessary]
    optional_consents: list[ConsentType] = [
        ConsentType.analytics,
        ConsentType.marketing,
        ConsentType.personalization,
        ConsentType.third_party,
    ]
    current_version: str = "1.0"
    policy_url: str | None = None
