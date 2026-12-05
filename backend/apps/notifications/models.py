"""SQLAlchemy models for in-app notifications."""

import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base
from core.pii_encryption import EncryptedString, EncryptedText


class NotificationType(str, enum.Enum):
    system = "system"
    chart_ready = "chart_ready"
    transit_alert = "transit_alert"
    yoga_detected = "yoga_detected"
    account = "account"
    billing = "billing"
    report_ready = "report_ready"
    report_failed = "report_failed"


class Notification(Base):
    """In-app notification for a user."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"), nullable=False, index=True
    )
    # PII fields encrypted at rest
    title: Mapped[str] = mapped_column(EncryptedString(255), nullable=False)
    message: Mapped[str] = mapped_column(EncryptedText, nullable=True)
    link: Mapped[str] = mapped_column(String(1024), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)