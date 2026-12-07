"""SQLAlchemy models for Astrologer Marketplace."""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from core.database import Base
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

# pgvector import (optional - requires pgvector extension)
try:
    from pgvector.sqlalchemy import Vector
    _HAS_PGVECTOR = True
except ImportError:
    Vector = None
    _HAS_PGVECTOR = False

if TYPE_CHECKING:
    from apps.auth.models import User
    from apps.tenant.models import Tenant


class AstrologerStatus(str, enum.Enum):
    """Status of an astrologer profile."""
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"


class Specialization(str, enum.Enum):
    """Astrologer specialization areas."""
    VEDIC = "vedic"
    WESTERN = "western"
    KP = "kp"
    NAADI = "naadi"
    JAIMINI = "jaimini"
    PRAJNA = "prajna"
    MEDICAL = "medical"
    FINANCIAL = "financial"
    RELATIONSHIP = "relationship"
    CAREER = "career"
    SPIRITUAL = "spiritual"
    GENERAL = "general"


class Astrologer(Base):
    """Astrologer profile in the marketplace."""

    __tablename__ = "astrologers"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True
    )
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tenants.id"), nullable=False, index=True
    )

    # Profile info
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    bio: Mapped[str] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str] = mapped_column(String(512), nullable=True)
    video_intro_url: Mapped[str] = mapped_column(String(512), nullable=True)

    # Credentials
    years_experience: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    certifications: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    education: Mapped[str] = mapped_column(Text, nullable=True)
    languages: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )  # ["en", "hi", "ta"]

    # Specializations
    primary_specialization: Mapped[Specialization] = mapped_column(
        SQLEnum(Specialization), default=Specialization.GENERAL, nullable=False
    )
    specializations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    # Pricing
    price_per_minute_cents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    min_session_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    max_session_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)

    # Availability
    timezone: Mapped[str] = mapped_column(String(50), default="UTC", nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[AstrologerStatus] = mapped_column(
        SQLEnum(AstrologerStatus), default=AstrologerStatus.PENDING, nullable=False, index=True
    )

    # Ratings
    average_rating: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_sessions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Settings
    auto_accept_bookings: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    requires_chart_for_booking: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    buffer_minutes_between_sessions: Mapped[int] = mapped_column(
        Integer, default=10, nullable=False
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped[User] = relationship("User", backref="astrologer_profile", lazy="raise")
    tenant: Mapped[Tenant] = relationship("Tenant", lazy="raise")
    schedules: Mapped[list[AstrologerSchedule]] = relationship(
        "AstrologerSchedule",
        back_populates="astrologer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list[AstrologerReview]] = relationship(
        "AstrologerReview",
        back_populates="astrologer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Astrologer(id={self.id}, name={self.display_name}, status={self.status})>"


class AstrologerSchedule(Base):
    """Recurring schedule for an astrologer."""

    __tablename__ = "astrologer_schedules"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    astrologer_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("astrologers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Day of week (0=Monday, 6=Sunday)
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)

    # Time range (in astrologer's timezone)
    start_time: Mapped[datetime] = mapped_column(Time, nullable=False)
    end_time: Mapped[datetime] = mapped_column(Time, nullable=False)

    # Exceptions
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    # Relationships
    astrologer: Mapped[Astrologer] = relationship(
        "Astrologer", back_populates="schedules", lazy="raise"
    )

    def __repr__(self) -> str:
        return (
            f"<AstrologerSchedule(astrologer_id={self.astrologer_id}, "
            f"day={self.day_of_week}, {self.start_time}-{self.end_time})>"
        )


class AstrologerReview(Base):
    """Review for an astrologer."""

    __tablename__ = "astrologer_reviews"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    astrologer_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("astrologers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    booking_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("astrologer_bookings.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )

    # Review content
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-5
    title: Mapped[str] = mapped_column(String(255), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=True)

    # Aspects ratings
    accuracy_rating: Mapped[int] = mapped_column(Integer, nullable=True)  # 1-5
    communication_rating: Mapped[int] = mapped_column(Integer, nullable=True)  # 1-5
    value_rating: Mapped[int] = mapped_column(Integer, nullable=True)  # 1-5

    # Status
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    astrologer_response: Mapped[str] = mapped_column(Text, nullable=True)
    astrologer_responded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    # Relationships
    astrologer: Mapped[Astrologer] = relationship(
        "Astrologer", back_populates="reviews", lazy="raise"
    )
    user: Mapped[User] = relationship("User", lazy="raise")

    def __repr__(self) -> str:
        return f"<AstrologerReview(astrologer_id={self.astrologer_id}, rating={self.rating})>"


# ---------------------------------------------------------------------------
# Vector Store Models (M3: pgvector + embedding model)
# ---------------------------------------------------------------------------

class AstrologerEmbedding(Base):
    """Vector embedding for astrologer profile semantic search."""

    __tablename__ = "astrologer_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    astrologer_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("astrologers.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tenants.id"), nullable=False, index=True
    )

    # Embedding vector (768 dimensions for sentence-transformers models)
    # Only available when pgvector is installed
    if _HAS_PGVECTOR and Vector is not None:
        embedding: Mapped[list[float]] = mapped_column(Vector(768), nullable=False)
    else:
        # Fallback: store as JSON array for SQLite/dev
        embedding: Mapped[list] = mapped_column(JSON, nullable=False)

    # Metadata
    model_name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )  # e.g., "sentence-transformers/all-MiniLM-L6-v2"
    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # SHA256 of source content

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<AstrologerEmbedding(astrologer_id={self.astrologer_id}, model={self.model_name})>"


class ClassicalText(Base):
    """Classical astrology texts for RAG (Parashara, Phaladeepika, Saravali, etc.)."""

    __tablename__ = "classical_texts"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tenants.id"), nullable=False, index=True
    )

    # Text identification
    source: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )  # "parashara", "phaladeepika", "saravali",
       # "brihat_parashara_hora_shastra", "jaimini_sutras"
    book: Mapped[str] = mapped_column(String(100), nullable=True)  # Book/section name
    chapter: Mapped[str] = mapped_column(String(100), nullable=True)  # Chapter/adhikara
    verse: Mapped[str] = mapped_column(String(50), nullable=True)  # Verse/sutra number

    # Content
    title: Mapped[str] = mapped_column(String(500), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(
        String(10), default="sa", nullable=False
    )  # Sanskrit, English, Hindi, etc.

    # Metadata
    tags: Mapped[list] = mapped_column(
        JSON, default=list, nullable=False
    )  # ["dasha", "yoga", "planet", "house"]
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<ClassicalText(source={self.source}, chapter={self.chapter}, verse={self.verse})>"


class ClassicalTextEmbedding(Base):
    """Vector embedding for classical text chunks (RAG)."""

    __tablename__ = "classical_text_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    text_id: Mapped[uuid.UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("classical_texts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tenants.id"), nullable=False, index=True
    )

    # Chunk info
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_content: Mapped[str] = mapped_column(Text, nullable=False)

    # Embedding vector (768 dimensions)
    if _HAS_PGVECTOR and Vector is not None:
        embedding: Mapped[list[float]] = mapped_column(Vector(768), nullable=False)
    else:
        embedding: Mapped[list] = mapped_column(JSON, nullable=False)

    # Metadata
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<ClassicalTextEmbedding(text_id={self.text_id}, chunk={self.chunk_index})>"


# Export pgvector availability
__all__ = [
    "_HAS_PGVECTOR",
    "Astrologer",
    "AstrologerEmbedding",
    "AstrologerReview",
    "AstrologerSchedule",
    "AstrologerStatus",
    "ClassicalText",
    "ClassicalTextEmbedding",
    "Specialization",
]
