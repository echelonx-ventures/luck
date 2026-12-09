"""SQLAlchemy models for authentication."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from core.database import Base
from core.pii_encryption import EncryptedString
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from apps.ai_chat.models import ChatSession
    from apps.reports.models import ReportJob


# Import dependent models at runtime to register them in SQLAlchemy's class registry
# These imports are done in a function to avoid circular imports
def _register_dependent_models() -> None:
    """Register dependent models in SQLAlchemy's class registry.
    Called at application startup to avoid circular import issues.
    """
    import apps.ai_chat.models
    import apps.dasha.models
    import apps.reports.models
    import apps.transit.models
    import apps.yoga.models  # noqa: F401


class Permission(str, Enum):
    """Granular action-level permissions, checked at route level via JWT claims."""
    SETTINGS_READ = "settings:read"
    SETTINGS_WRITE = "settings:write"
    TENANT_READ = "tenant:read"
    TENANT_WRITE = "tenant:write"
    TENANT_CREATE = "tenant:create"
    TENANT_UPDATE = "tenant:update"
    TENANT_DELETE = "tenant:delete"
    USER_READ = "user:read"
    USER_CREATE = "user:create"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    AUDIT_READ = "audit:read"


# ── Role → set of Permission strings ────────────────────────────────────────
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {p.value for p in Permission},
    "admin": {
        Permission.SETTINGS_READ.value,
        Permission.SETTINGS_WRITE.value,
        Permission.TENANT_READ.value,
        Permission.TENANT_WRITE.value,
        Permission.TENANT_CREATE.value,
        Permission.TENANT_UPDATE.value,
        Permission.TENANT_DELETE.value,
        Permission.USER_READ.value,
        Permission.USER_CREATE.value,
        Permission.USER_UPDATE.value,
        Permission.USER_DELETE.value,
        Permission.AUDIT_READ.value,
    },
    "user": {
        Permission.SETTINGS_READ.value,
        Permission.TENANT_READ.value,
        Permission.USER_READ.value,
    },
}


def permissions_for_role(role: str) -> list[str]:
    """Return the sorted list of permission strings for a given role name."""
    return sorted(ROLE_PERMISSIONS.get(role, set()))


class User(Base):
    """End-user account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # PII fields encrypted at rest
    email: Mapped[str] = mapped_column(
        EncryptedString(255), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(EncryptedString(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Password reset fields (token is already a hash, not PII)
    reset_token: Mapped[str] = mapped_column(String(128), nullable=True, index=True)
    reset_token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Account lockout (brute-force protection)
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, server_default="0"
    )
    locked_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Two-factor authentication (TOTP)
    totp_secret: Mapped[str] = mapped_column(Text, nullable=True)
    two_fa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationships - use string references to avoid circular imports
    report_jobs: Mapped[list["ReportJob"]] = relationship(
        "ReportJob", back_populates="user", lazy="raise"
    )
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        "ChatSession", back_populates="user", lazy="raise"
    )


class RefreshToken(Base):
    """Server-side refresh token storage for security (rotation, revocation)."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(500), nullable=True)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=True)  # IPv4 or IPv6

    # Relationship
    user: Mapped["User"] = relationship("User", backref="refresh_tokens")
