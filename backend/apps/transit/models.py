"""Transit Reading model – stores computed transit interpretations."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from apps.auth.models import Base


class TransitReading(Base):
    """A computed transit reading linked to a birth chart."""

    __tablename__ = "transit_readings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chart_id = Column(String(36), ForeignKey("birth_charts.id", ondelete="CASCADE"), nullable=False, index=True)

    transit_date = Column(DateTime, nullable=False)
    transit_type = Column(String(50), nullable=False, default="solar_return")

    transiting_planet = Column(String(30), nullable=False)
    transiting_sign = Column(String(30), nullable=False)
    transiting_longitude = Column(Integer, nullable=False)

    affected_house = Column(Integer, nullable=True)
    affected_planet = Column(String(30), nullable=True)

    aspect_type = Column(String(30), nullable=True)
    interpretation = Column(Text, nullable=True)

    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default="now()",
    )

    birth_chart = relationship("BirthChart", back_populates="transit_readings")

    def __repr__(self):
        return f"<TransitReading(planet={self.transiting_planet}, date={self.transit_date})>"
