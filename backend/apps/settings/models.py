"""Platform setting model with encrypted value storage."""

import enum
from datetime import datetime

from core.database import Base
from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship


class AuditLog(Base):
    """Log of admin / platform configuration changes with immutable hash chain."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(256), nullable=True)
    details: Mapped[str] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ── Hash chain for immutability ──
    # previous_hash: SHA-256 hash of the previous log entry (for chaining)
    previous_hash: Mapped[str] = mapped_column(String(64), nullable=True, index=True)
    # current_hash: SHA-256 hash of this entry's content + previous_hash
    current_hash: Mapped[str] = mapped_column(String(64), nullable=True, index=True)

    tenant = relationship("Tenant", foreign_keys=[tenant_id])
    user = relationship("User", foreign_keys=[user_id])

    def compute_hash(self, previous_hash: str | None = None) -> str:
        """Compute SHA-256 hash of this entry for the immutable chain.

        Hash includes: id, tenant_id, user_id, action, resource_type, resource_id,
        details, ip_address, user_agent, created_at, and previous_hash.
        """
        import hashlib
        import json

        content = {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "details": self.details,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "previous_hash": previous_hash,
        }
        # Deterministic JSON serialization
        content_str = json.dumps(content, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(content_str.encode()).hexdigest()


class SettingCategory(str, enum.Enum):
    system = "system"
    encryption = "encryption"
    api = "api"
    smtp = "smtp"
    astrology = "astrology"
    rate_limit = "rate_limit"
    payment = "payment"
    i18n = "i18n"
    auth = "auth"
    provider = "provider"


class DataRetentionTarget(str, enum.Enum):
    """Data types that can have retention policies."""
    audit_logs = "audit_logs"
    refresh_tokens = "refresh_tokens"
    notifications = "notifications"
    transit_readings = "transit_readings"
    dasha_periods = "dasha_periods"
    yoga_readings = "yoga_readings"
    birth_charts = "birth_charts"


class ConsentType(str, enum.Enum):
    """Types of consent that can be requested from users."""
    necessary = "necessary"          # Essential cookies, session management
    analytics = "analytics"          # Analytics, usage tracking
    marketing = "marketing"          # Marketing emails, personalized ads
    personalization = "personalization"  # Content personalization
    third_party = "third_party"      # Third-party integrations, social media


class ConsentStatus(str, enum.Enum):
    """Status of user consent."""
    granted = "granted"
    denied = "denied"
    withdrawn = "withdrawn"


class UserConsent(Base):
    """User consent records for GDPR/ePrivacy compliance.

    Each record tracks a user's consent decision for a specific consent type.
    Supports granular consent per type with audit trail.
    """

    __tablename__ = "user_consents"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=True
    )
    consent_type: Mapped[ConsentType] = mapped_column(
        Enum(ConsentType, name="consent_type"), nullable=False, index=True
    )
    status: Mapped[ConsentStatus] = mapped_column(
        Enum(ConsentStatus, name="consent_status"), nullable=False
    )
    # Version of consent text/policy user agreed to
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    # IP address when consent was given/changed
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)
    # User agent for audit trail
    user_agent: Mapped[str] = mapped_column(String(1024), nullable=True)
    # When consent was granted/denied
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # When consent was last updated
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    tenant = relationship("Tenant", foreign_keys=[tenant_id])

    # Unique constraint: one consent record per user per type
    # (enforced at application level, DB index for queries)


class DataRetentionPolicy(Base):
    """Data retention policy for automatic purging of old data.

    Each policy defines how long to keep a specific type of data before
    automatic deletion. Policies can be global or per-tenant.
    """

    __tablename__ = "data_retention_policies"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=True
    )
    target: Mapped[DataRetentionTarget] = mapped_column(
        Enum(DataRetentionTarget, name="data_retention_target"), nullable=False
    )
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    tenant = relationship("Tenant", foreign_keys=[tenant_id])

    # Unique constraint: one active policy per tenant per target
    # (using a composite index for partial uniqueness would be ideal)


class PurgeLog(Base):
    """Log of automatic data purge operations."""

    __tablename__ = "purge_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=True
    )
    target: Mapped[DataRetentionTarget] = mapped_column(
        Enum(DataRetentionTarget, name="purge_log_target"), nullable=False
    )
    policy_id: Mapped[int] = mapped_column(
        ForeignKey("data_retention_policies.id", ondelete="SET NULL"), nullable=True
    )
    records_deleted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="running", nullable=False)  # running, completed, failed
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # Relationships
    tenant = relationship("Tenant", foreign_keys=[tenant_id])
    policy = relationship("DataRetentionPolicy", foreign_keys=[policy_id])


class PlatformSetting(Base):
    """Runtime configurable platform setting — value is encrypted at rest.

    Only bootstrapping env vars (database_url, encryption key, etc.) remain
    in ``.env``; everything else lives here and is configurable from the admin UI.
    """

    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)

    # Encrypted via Fernet (LUCK_SETTINGS_ENCRYPTION_KEY)
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=True)

    # Plain text for non-secret settings
    value: Mapped[str] = mapped_column(Text, nullable=True)

    category: Mapped[SettingCategory] = mapped_column(
        PGEnum(SettingCategory, name="settingcategory", create_type=False), nullable=False
    )

    # If True, the value is a secret and won't be returned in list endpoints
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    description: Mapped[str] = mapped_column(String(500), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# ── Default settings seeded on first deploy ──────────────────────────────────
# Each entry: (key, value, category, is_secret, description)

DEFAULT_SETTINGS: list[tuple[str, str | None, SettingCategory, bool, str]] = [
    # ── API ──
    ("api_rate_limit_per_minute", "60", SettingCategory.api, False, "API rate limit (requests/minute)"),
    # ── CORS ──
    ("cors_origins", "http://localhost:3000", SettingCategory.api, False, "Allowed CORS origins (comma-separated)"),
    # ── JWT ──
    ("jwt_algorithm", "HS256", SettingCategory.auth, False, "JWT signing algorithm"),
    ("jwt_expire_minutes", "1440", SettingCategory.auth, False, "JWT access token expiry (minutes)"),
    # ── SMTP ──
    ("smtp_host", "localhost", SettingCategory.smtp, False, "SMTP server hostname"),
    ("smtp_port", "587", SettingCategory.smtp, False, "SMTP server port"),
    ("smtp_user", "", SettingCategory.smtp, False, "SMTP username"),
    ("smtp_password", None, SettingCategory.smtp, True, "SMTP password (secret)"),
    ("from_email", "noreply@luck.example.com", SettingCategory.smtp, False, "From-address for outgoing emails"),
    # ── Astrology ──
    ("ephemeris_precision", "0.01", SettingCategory.astrology, False, "Ephemeris calculation precision"),
    ("default_ayanamsa", "lahiri", SettingCategory.astrology, False, "Default ayanamsa system"),
    ("default_house_system", "placidus", SettingCategory.astrology, False, "Default house system"),
    # ── i18n ──
    ("default_locale", "en", SettingCategory.i18n, False, "Default language locale code"),
    ("supported_locales", "en,sa,hi,te,ta,kn,ml", SettingCategory.i18n, False,
     "Comma-separated supported locale codes"),
    # ── Payment ──
    ("stripe_webhook_secret", None, SettingCategory.payment, True, "Stripe webhook signing secret"),
    # ── Multi-tenant ──
    ("default_tenant_slug", "default", SettingCategory.system, False, "Default tenant identifier"),
    ("enforce_tenant_isolation", "True", SettingCategory.system, False, "Enforce tenant data isolation"),
    # ── Cache ──
    ("cache_ttl", "300", SettingCategory.system, False, "Default cache TTL (seconds)"),
    # ── App ──
    ("app.name", "Luck", SettingCategory.system, False, "Application display name"),
    ("debug", "False", SettingCategory.system, False, "Enable debug mode"),
    # ── Rate limit default ──
    ("rate_limit_enabled", "True", SettingCategory.rate_limit, False, "Enable global rate limiter"),
    # ── Redis rate limiter (tenant-scoped) ──
    ("redis_rate_limit_enabled", "True", SettingCategory.rate_limit, False, "Enable Redis-backed tenant-scoped rate limiter"),
    ("redis_rate_limit_per_minute", "100", SettingCategory.rate_limit, False, "Default Redis rate limit (requests/minute per tenant)"),
    ("redis_rate_limit_per_user_per_minute", "30", SettingCategory.rate_limit, False, "Redis rate limit per user (requests/minute)"),
    ("redis_rate_limit_burst_multiplier", "2", SettingCategory.rate_limit, False, "Burst multiplier for short-term traffic spikes"),
    ("redis_rate_limit_window_seconds", "60", SettingCategory.rate_limit, False, "Rate limit window in seconds"),
    # ── PII Encryption ──
    ("pii_encryption_key", None, SettingCategory.encryption, True, "Fernet key for PII field encryption (secret)"),
    ("pii_encryption_enabled", "True", SettingCategory.encryption, False, "Enable PII field-level encryption at rest"),
]
