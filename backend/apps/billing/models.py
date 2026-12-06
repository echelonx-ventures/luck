"""SQLAlchemy models for billing and subscriptions."""

import enum as py_enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from core.database import Base
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from apps.tenant.models import Tenant


class BillingInterval(str, py_enum.Enum):
    """Billing interval for subscription plans."""
    month = "month"
    year = "year"


class SubscriptionStatus(str, py_enum.Enum):
    """Stripe subscription statuses."""
    active = "active"
    trialing = "trialing"
    past_due = "past_due"
    canceled = "canceled"
    unpaid = "unpaid"
    incomplete = "incomplete"
    incomplete_expired = "incomplete_expired"
    paused = "paused"


class InvoiceStatus(str, py_enum.Enum):
    """Invoice status."""
    draft = "draft"
    open = "open"
    paid = "paid"
    void = "void"
    uncollectible = "uncollectible"


class PaymentStatus(str, py_enum.Enum):
    """Payment intent status."""
    succeeded = "succeeded"
    pending = "pending"
    requires_payment_method = "requires_payment_method"
    requires_confirmation = "requires_confirmation"
    requires_action = "requires_action"
    requires_capture = "requires_capture"
    canceled = "canceled"
    failed = "failed"


class Currency(str, py_enum.Enum):
    """Supported currencies (ISO 4217)."""
    usd = "usd"
    eur = "eur"
    inr = "inr"
    gbp = "gbp"
    cad = "cad"
    aud = "aud"
    jpy = "jpy"
    sgd = "sgd"


class BillingPlan(Base):
    """Subscription plan definition (mirrors Stripe Price/Product)."""

    __tablename__ = "billing_plans"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    stripe_product_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    stripe_price_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )

    # Plan details
    name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=True
    )

    # Pricing
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )  # in currency units (e.g., 29.00)
    currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="currency"),
        nullable=False,
        default=Currency.usd,
    )
    interval: Mapped[BillingInterval] = mapped_column(
        SQLEnum(BillingInterval, name="billing_interval"),
        nullable=False,
    )
    interval_count: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )

    # Features & limits (JSON)
    features: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    # Visibility
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    # Trial
    trial_period_days: Mapped[int] = mapped_column(
        Integer, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Subscription(Base):
    """Tenant subscription to a billing plan."""

    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    # Stripe references
    stripe_subscription_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    stripe_customer_id: Mapped[str] = mapped_column(
        String(100), nullable=True, index=True
    )
    stripe_price_id: Mapped[str] = mapped_column(
        String(100), nullable=True
    )

    # Status
    status: Mapped[SubscriptionStatus] = mapped_column(
        SQLEnum(SubscriptionStatus, name="subscription_status"),
        nullable=False,
        default=SubscriptionStatus.incomplete,
    )

    # Billing cycle
    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    current_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Trial
    trial_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    trial_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Cancellation
    cancel_at_period_end: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    canceled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_reason: Mapped[str] = mapped_column(
        Text, nullable=True
    )

    # Pause
    paused_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    pause_collection_behavior: Mapped[str] = mapped_column(
        String(50), nullable=True
    )

    # Metadata
    meta_data: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant", foreign_keys=[tenant_id], backref="subscription"
    )
    plan: Mapped["BillingPlan"] = relationship(
        "BillingPlan", foreign_keys=[plan_id], backref="subscriptions"
    )
    invoices: Mapped[list["Invoice"]] = relationship(
        "Invoice", back_populates="subscription", cascade="all, delete-orphan"
    )


class Invoice(Base):
    """Invoice for a subscription period."""

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Stripe reference
    stripe_invoice_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    stripe_payment_intent_id: Mapped[str] = mapped_column(
        String(100), nullable=True
    )

    # Invoice details
    number: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        SQLEnum(InvoiceStatus, name="invoice_status"),
        nullable=False,
        default=InvoiceStatus.draft,
    )

    # Amounts
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    tax: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )
    currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="invoice_currency"),
        nullable=False,
        default=Currency.usd,
    )

    # Tax details
    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), nullable=True
    )  # e.g., 0.18 for 18% GST
    tax_type: Mapped[str] = mapped_column(
        String(20), nullable=True
    )  # gst, vat, sales_tax, etc.
    tax_number: Mapped[str] = mapped_column(
        String(50), nullable=True
    )  # GSTIN, VAT number, etc.
    tax_country: Mapped[str] = mapped_column(
        String(2), nullable=True
    )  # ISO country code
    tax_region: Mapped[str] = mapped_column(
        String(50), nullable=True
    )  # State/province
    tax_breakdown: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )  # Detailed tax breakdown

    # Period
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Dates
    invoice_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    due_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    voided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # PDF
    pdf_url: Mapped[str] = mapped_column(
        String(500), nullable=True
    )
    hosted_invoice_url: Mapped[str] = mapped_column(
        String(500), nullable=True
    )

    # Attempts
    attempt_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    next_payment_attempt: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Dunning
    dunning_stage: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )  # 0 = not in dunning, 1-3 = stages
    dunning_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    grace_period_ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finalized_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Metadata
    meta_data: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    subscription: Mapped["Subscription"] = relationship(
        "Subscription", back_populates="invoices"
    )
    tenant: Mapped["Tenant"] = relationship("Tenant", foreign_keys=[tenant_id])
    payments: Mapped[list["Payment"]] = relationship(
        "Payment", back_populates="invoice", cascade="all, delete-orphan"
    )

    # Unique constraint: one invoice per subscription per period
    __table_args__ = (
        UniqueConstraint(
            "subscription_id", "period_start", name="uq_invoice_subscription_period"
        ),
    )


class Payment(Base):
    """Payment record for an invoice."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Stripe reference
    stripe_payment_intent_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    stripe_charge_id: Mapped[str] = mapped_column(
        String(100), nullable=True
    )

    # Amount
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="payment_currency"),
        nullable=False,
        default=Currency.usd,
    )

    # Status
    status: Mapped[PaymentStatus] = mapped_column(
        SQLEnum(PaymentStatus, name="payment_status"),
        nullable=False,
        default=PaymentStatus.pending,
    )

    # Payment method
    payment_method_type: Mapped[str] = mapped_column(
        String(50), nullable=True
    )  # card, bank_transfer, etc.
    payment_method_details: Mapped[dict] = mapped_column(
        JSON, default=dict, nullable=False
    )

    # Receipt
    receipt_url: Mapped[str] = mapped_column(
        String(500), nullable=True
    )
    receipt_number: Mapped[str] = mapped_column(
        String(50), nullable=True
    )

    # Failure
    failure_code: Mapped[str] = mapped_column(
        String(50), nullable=True
    )
    failure_message: Mapped[str] = mapped_column(
        Text, nullable=True
    )

    # Refund
    refunded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    refund_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    refund_reason: Mapped[str] = mapped_column(
        String(100), nullable=True
    )
    stripe_refund_id: Mapped[str] = mapped_column(
        String(100), nullable=True, index=True
    )

    # Dispute / Chargeback
    dispute_id: Mapped[str] = mapped_column(
        String(100), nullable=True, index=True
    )
    dispute_status: Mapped[str] = mapped_column(
        String(50), nullable=True
    )
    # dispute_status values: warning_needs_response, warning_under_review,
    # warning_closed, needs_response, under_review, charge_refunded, won, lost
    dispute_reason: Mapped[str] = mapped_column(
        String(100), nullable=True
    )
    # dispute_reason values: fraudulent, unrecognized, duplicate,
    # subscription_canceled, product_unacceptable, product_not_received,
    # credit_not_processed, general
    dispute_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    dispute_currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="dispute_currency"), nullable=True
    )
    dispute_initiated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dispute_closed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dispute_evidence_due_by: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    dispute_evidence_submitted: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    # Timestamps
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    invoice: Mapped["Invoice"] = relationship(
        "Invoice", back_populates="payments"
    )
    tenant: Mapped["Tenant"] = relationship(
        "Tenant", foreign_keys=[tenant_id]
    )


class UsageRecord(Base):
    """Usage metering record for metered billing."""

    __tablename__ = "usage_records"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Stripe reference
    stripe_subscription_item_id: Mapped[str] = mapped_column(
        String(100), nullable=True
    )

    # Metered metric
    metric_name: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )  # e.g., "charts_generated", "api_calls"
    quantity: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    # Period
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Reference
    reference_id: Mapped[str] = mapped_column(
        String(100), nullable=True
    )  # e.g., chart_id
    reference_type: Mapped[str] = mapped_column(
        String(50), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Unique: one record per subscription per metric per timestamp
    __table_args__ = (
        Index(
            "ix_usage_subscription_metric_timestamp",
            "subscription_id",
            "metric_name",
            "timestamp",
        ),
    )


class WebhookEvent(Base):
    """Stripe webhook event log for audit and replay."""

    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    stripe_event_id: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    api_version: Mapped[str] = mapped_column(
        String(20), nullable=True
    )

    # Processing
    processed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    processing_error: Mapped[str] = mapped_column(
        Text, nullable=True
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    # Payload
    payload: Mapped[str] = mapped_column(
        Text, nullable=False
    )  # JSON

    # Request info
    request_ip: Mapped[str] = mapped_column(
        String(45), nullable=True
    )
    request_signature: Mapped[str] = mapped_column(
        String(255), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ExchangeRate(Base):
    """Exchange rate for currency conversion."""

    __tablename__ = "exchange_rates"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    base_currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="base_currency"),
        nullable=False,
        index=True,
    )
    target_currency: Mapped[Currency] = mapped_column(
        SQLEnum(Currency, name="target_currency"),
        nullable=False,
        index=True,
    )
    rate: Mapped[Decimal] = mapped_column(
        Numeric(20, 8), nullable=False
    )  # 1 base = X target
    source: Mapped[str] = mapped_column(
        String(50), nullable=False, default="manual"
    )  # manual, fixer, exchangerate, stripe
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )  # Rate date
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Unique: one rate per base/target per date
    __table_args__ = (
        UniqueConstraint(
            "base_currency", "target_currency", "date",
            name="uq_exchange_rate_base_target_date"
        ),
    )
