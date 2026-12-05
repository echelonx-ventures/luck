"""Tenant model for multi-tenancy."""
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base
from core.pii_encryption import EncryptedString, EncryptedText

if TYPE_CHECKING:
    from apps.reports.models import ReportJob
    from apps.ai_chat.models import ChatSession


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # PII fields encrypted at rest
    name: Mapped[str] = mapped_column(EncryptedString(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    domain: Mapped[str] = mapped_column(EncryptedString(255), unique=True, nullable=True, index=True)
    plan: Mapped[str] = mapped_column(String(50), default="free")
    features: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Default language for this tenant
    default_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    # settings may contain PII - encrypt
    settings: Mapped[dict] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    report_jobs: Mapped[list["ReportJob"]] = relationship(
        "ReportJob", back_populates="tenant", lazy="raise"
    )
    chat_sessions: Mapped[list["ChatSession"]] = relationship(
        "ChatSession", back_populates="tenant", lazy="raise"
    )
