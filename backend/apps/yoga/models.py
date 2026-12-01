"""Yoga Reading model – stores computed Vedic yoga interpretations."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from apps.auth.models import Base


class YogaReading(Base):
    """A computed yoga reading linked to a birth chart."""

    __tablename__ = "yoga_readings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chart_id = Column(String(36), ForeignKey("birth_charts.id", ondelete="CASCADE"), nullable=False, index=True)

    yoga_name = Column(String(80), nullable=False)
    yoga_type = Column(String(50), nullable=False, default="raj_yoga")
    description = Column(Text, nullable=True)

    involved_planets = Column(Text, nullable=True)  # JSON array
    involved_houses = Column(Text, nullable=True)    # JSON array

    strength = Column(Integer, nullable=True)  # 1-10
    is_active = Column(Integer, default=1)     # boolean flag

    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default="now()",
    )

    birth_chart = relationship("BirthChart", back_populates="yoga_readings")

    def __repr__(self):
        return f"<YogaReading(name={self.yoga_name}, strength={self.strength})>"
