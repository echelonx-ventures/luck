"""Dasha Period model – stores computed Vimshopaka and other dasha periods."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from apps.auth.models import Base


class DashaPeriod(Base):
    """A computed dasha period linked to a birth chart."""

    __tablename__ = "dasha_periods"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chart_id = Column(String(36), ForeignKey("birth_charts.id", ondelete="CASCADE"), nullable=False, index=True)

    dasha_type = Column(String(50), nullable=False, default="vimsopaka")
    mahadasha_planet = Column(String(30), nullable=False)
    antardasha_planet = Column(String(30), nullable=True)
    pratyantardasha = Column(String(30), nullable=True)

    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)

    created_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default="now()",
    )

    birth_chart = relationship("BirthChart", back_populates="dasha_periods")

    def __repr__(self):
        return f"<DashaPeriod(maha={self.mahadasha_planet}, {self.start_date} -> {self.end_date})>"
