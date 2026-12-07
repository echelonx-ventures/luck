"""Birth Chart model - stores birth data and computed chart results."""

import uuid
from datetime import UTC, datetime

from apps.auth.models import Base
from core.pii_encryption import EncryptedString, EncryptedText
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship


class BirthChart(Base):
    """A user's computed birth (horoscope) chart."""

    __tablename__ = "birth_charts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tenant_id = Column(
        Integer, ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # PII fields encrypted at rest
    name = Column(EncryptedString(255), nullable=False)

    # birth data (PII - encrypted)
    birth_year = Column(Integer, nullable=False)
    birth_month = Column(Integer, nullable=False)
    birth_day = Column(Integer, nullable=False)
    birth_hour = Column(Float, nullable=False, default=0.0)
    birth_minute = Column(Float, nullable=False, default=0.0)
    birth_second = Column(Float, nullable=False, default=0.0)
    birth_latitude = Column(Float, nullable=False)
    birth_longitude = Column(Float, nullable=False)
    timezone = Column(EncryptedString(64), nullable=False, default="Asia/Kolkata")

    # calculation parameters
    ayanamsa = Column(String(50), nullable=False, default="lahiri")
    house_system = Column(String(50), nullable=False, default="placidus")

    # results (encrypted as may contain PII)
    calculated_data = Column(EncryptedText, nullable=True)  # JSON string

    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        server_default="now()",
    )
    updated_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        server_default="now()",
        onupdate=lambda: datetime.now(UTC).replace(tzinfo=None),
    )

    # relationships
    user = relationship("User", backref="birth_charts")
    tenant = relationship("Tenant", backref="birth_charts")
    dasha_periods = relationship(
        "DashaPeriod", back_populates="birth_chart", cascade="all, delete-orphan"
    )
    transit_readings = relationship(
        "TransitReading", back_populates="birth_chart", cascade="all, delete-orphan"
    )
    yoga_readings = relationship(
        "YogaReading", back_populates="birth_chart", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<BirthChart(id={self.id}, name={self.name!r})>"
