"""Database models for report generation jobs."""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from core.database import Base

if TYPE_CHECKING:
    from apps.auth.models import User
    from apps.tenant.models import Tenant
from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship


class ReportType(str, enum.Enum):
    """Type of report."""
    BIRTH_CHART = "birth_chart"
    KUNDALI_MATCH = "kundali_match"
    YEARLY_PREDICTION = "yearly_prediction"


class ReportJobStatus(str, enum.Enum):
    """Status of report generation job."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ReportJob(Base):
    """Async report generation job tracking."""

    __tablename__ = "report_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)

    report_type: Mapped[ReportType] = mapped_column(
        SQLEnum(ReportType), nullable=False, index=True
    )
    status: Mapped[ReportJobStatus] = mapped_column(
        SQLEnum(ReportJobStatus), default=ReportJobStatus.PENDING, nullable=False, index=True
    )

    # Input configuration (JSON)
    chart_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    white_label_config: Mapped[dict] = mapped_column(JSON, nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)

    # Type-specific options
    include_dasha: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_yogas: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_transits: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_aspects: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_manglik: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_detailed_breakdown: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_monthly: Mapped[bool] = mapped_column(default=True, nullable=False)
    include_remedies: Mapped[bool] = mapped_column(default=True, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=True)

    # Output
    file_path: Mapped[str] = mapped_column(String(512), nullable=True)
    file_size: Mapped[int] = mapped_column(Integer, nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships - use string references to avoid circular imports
    user: Mapped[User] = relationship("User", back_populates="report_jobs", lazy="raise")
    tenant: Mapped[Tenant] = relationship("Tenant", back_populates="report_jobs", lazy="raise")

    def __repr__(self) -> str:
        return f"<ReportJob(id={self.id}, type={self.report_type}, status={self.status})>"
