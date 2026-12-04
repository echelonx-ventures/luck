"""SQLAlchemy models for webhook delivery."""

import enum
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class WebhookEventType(str, enum.Enum):
    """Supported webhook event types."""
    # Billing events
    invoice_created = "invoice.created"
    invoice_updated = "invoice.updated"
    invoice_paid = "invoice.paid"
    invoice_payment_failed = "invoice.payment_failed"
    subscription_created = "subscription.created"
    subscription_updated = "subscription.updated"
    subscription_canceled = "subscription.canceled"
    subscription_renewed = "subscription.renewed"
    payment_succeeded = "payment.succeeded"
    payment_failed = "payment.failed"
    payment_refunded = "payment.refunded"
    dispute_created = "dispute.created"
    dispute_closed = "dispute.closed"

    # Chart events
    chart_created = "chart.created"
    chart_updated = "chart.updated"
    chart_completed = "chart.completed"

    # User events
    user_created = "user.created"
    user_updated = "user.updated"
    user_deleted = "user.deleted"

    # Tenant events
    tenant_created = "tenant.created"
    tenant_updated = "tenant.updated"

    # Custom events
    custom = "custom"


class WebhookEndpoint(Base):
    """Configured webhook endpoint for receiving events."""

    __tablename__ = "webhook_endpoints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # PII fields encrypted at rest
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    secret: Mapped[str] = mapped_column(String(255), nullable=False)  # For HMAC signature
    events: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)  # List of event types to subscribe to
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    # Retry configuration
    max_retries: Mapped[int] = mapped_column(default=5, nullable=False)
    retry_delay_base: Mapped[int] = mapped_column(default=60, nullable=False)  # Base delay in seconds (exponential backoff)
    timeout: Mapped[int] = mapped_column(default=30, nullable=False)  # Request timeout in seconds
    # Headers
    custom_headers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # Stats
    total_deliveries: Mapped[int] = mapped_column(default=0, nullable=False)
    successful_deliveries: Mapped[int] = mapped_column(default=0, nullable=False)
    failed_deliveries: Mapped[int] = mapped_column(default=0, nullable=False)
    last_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    deliveries: Mapped[list["WebhookDelivery"]] = relationship("WebhookDelivery", back_populates="endpoint", lazy="dynamic")


class WebhookDelivery(Base):
    """Record of a webhook delivery attempt."""

    __tablename__ = "webhook_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    endpoint_id: Mapped[int] = mapped_column(
        ForeignKey("webhook_endpoints.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    # Request details
    request_headers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    request_body: Mapped[str] = mapped_column(Text, nullable=False)
    # Response details
    response_status: Mapped[int] = mapped_column(Integer, nullable=True)
    response_headers: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    response_body: Mapped[str] = mapped_column(Text, nullable=True)
    # Delivery status
    success: Mapped[bool] = mapped_column(default=False, nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    # Retry tracking
    attempt: Mapped[int] = mapped_column(default=1, nullable=False)
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    # Timing
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    endpoint: Mapped["WebhookEndpoint"] = relationship("WebhookEndpoint", back_populates="deliveries")