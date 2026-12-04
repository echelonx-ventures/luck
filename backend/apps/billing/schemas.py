"""Pydantic schemas for billing API."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from apps.billing.models import (
    BillingInterval,
    Currency,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
)


# =============================================================================
# Billing Plan Schemas
# =============================================================================


class BillingPlanBase(BaseModel):
    """Base schema for billing plan."""

    stripe_product_id: str = Field(..., min_length=1, max_length=100)
    stripe_price_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    amount: Decimal = Field(..., ge=0, decimal_places=2)
    currency: Currency = Currency.usd
    interval: BillingInterval
    interval_count: int = Field(default=1, ge=1)
    features: dict = Field(default_factory=dict)
    is_active: bool = True
    is_public: bool = True
    sort_order: int = 0
    trial_period_days: Optional[int] = Field(default=None, ge=0)


class BillingPlanCreate(BillingPlanBase):
    """Schema for creating a billing plan."""

    pass


class BillingPlanUpdate(BaseModel):
    """Schema for updating a billing plan."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
    amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    currency: Optional[Currency] = None
    interval: Optional[BillingInterval] = None
    interval_count: Optional[int] = Field(default=None, ge=1)
    features: Optional[dict] = None
    is_active: Optional[bool] = None
    is_public: Optional[bool] = None
    sort_order: Optional[int] = None
    trial_period_days: Optional[int] = Field(default=None, ge=0)


class BillingPlanResponse(BillingPlanBase):
    """Schema for billing plan response."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BillingPlanListResponse(BaseModel):
    """Schema for billing plan list response."""

    plans: list[BillingPlanResponse]
    total: int


# =============================================================================
# Subscription Schemas
# =============================================================================


class SubscriptionBase(BaseModel):
    """Base schema for subscription."""

    plan_id: int
    stripe_subscription_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    stripe_price_id: Optional[str] = None
    status: SubscriptionStatus = SubscriptionStatus.incomplete
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    trial_start: Optional[datetime] = None
    trial_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    cancellation_reason: Optional[str] = None
    paused_at: Optional[datetime] = None
    pause_collection_behavior: Optional[str] = None
    metadata: dict = Field(default_factory=dict, alias="meta_data")


class SubscriptionCreate(SubscriptionBase):
    """Schema for creating a subscription."""

    pass


class SubscriptionUpdate(BaseModel):
    """Schema for updating a subscription."""

    plan_id: Optional[int] = None
    status: Optional[SubscriptionStatus] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    trial_start: Optional[datetime] = None
    trial_end: Optional[datetime] = None
    cancel_at_period_end: Optional[bool] = None
    cancellation_reason: Optional[str] = None
    paused_at: Optional[datetime] = None
    pause_collection_behavior: Optional[str] = None
    metadata: Optional[dict] = Field(default=None, alias="meta_data")


class SubscriptionResponse(SubscriptionBase):
    """Schema for subscription response."""

    id: int
    tenant_id: int
    created_at: datetime
    updated_at: datetime

    # Computed fields
    is_active: bool = False
    is_trialing: bool = False
    is_past_due: bool = False
    days_until_renewal: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

    @field_validator("is_active", mode="before")
    @classmethod
    def compute_is_active(cls, v, info):
        status = info.data.get("status")
        return status in (SubscriptionStatus.active, SubscriptionStatus.trialing)

    @field_validator("is_trialing", mode="before")
    @classmethod
    def compute_is_trialing(cls, v, info):
        return info.data.get("status") == SubscriptionStatus.trialing

    @field_validator("is_past_due", mode="before")
    @classmethod
    def compute_is_past_due(cls, v, info):
        return info.data.get("status") == SubscriptionStatus.past_due


class SubscriptionDetailResponse(SubscriptionResponse):
    """Schema for detailed subscription response with plan info."""

    plan: Optional[BillingPlanResponse] = None
    invoices: list["InvoiceResponse"] = []


# =============================================================================
# Invoice Schemas
# =============================================================================


class InvoiceBase(BaseModel):
    """Base schema for invoice."""

    subscription_id: int
    tenant_id: int
    stripe_invoice_id: Optional[str] = None
    stripe_payment_intent_id: Optional[str] = None
    number: str = Field(..., min_length=1, max_length=50)
    status: InvoiceStatus = InvoiceStatus.draft
    subtotal: Decimal = Field(default=0, ge=0, decimal_places=2)
    tax: Decimal = Field(default=0, ge=0, decimal_places=2)
    total: Decimal = Field(default=0, ge=0, decimal_places=2)
    currency: Currency = Currency.usd
    period_start: datetime
    period_end: datetime
    invoice_date: datetime
    due_date: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    voided_at: Optional[datetime] = None
    pdf_url: Optional[str] = None
    hosted_invoice_url: Optional[str] = None
    attempt_count: int = 0
    next_payment_attempt: Optional[datetime] = None
    # Tax fields
    tax_rate: Optional[Decimal] = Field(default=None, ge=0, decimal_places=4)
    tax_type: Optional[str] = None
    tax_number: Optional[str] = None
    tax_country: Optional[str] = None
    tax_region: Optional[str] = None
    tax_breakdown: dict = Field(default_factory=dict)
    metadata: dict = Field(default_factory=dict, alias="meta_data")


class InvoiceCreate(InvoiceBase):
    """Schema for creating an invoice."""

    pass


class InvoiceUpdate(BaseModel):
    """Schema for updating an invoice."""

    status: Optional[InvoiceStatus] = None
    subtotal: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    tax: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    total: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    due_date: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    voided_at: Optional[datetime] = None
    pdf_url: Optional[str] = None
    hosted_invoice_url: Optional[str] = None
    attempt_count: Optional[int] = None
    next_payment_attempt: Optional[datetime] = None
    # Tax fields
    tax_rate: Optional[Decimal] = Field(default=None, ge=0, decimal_places=4)
    tax_type: Optional[str] = None
    tax_number: Optional[str] = None
    tax_country: Optional[str] = None
    tax_region: Optional[str] = None
    tax_breakdown: Optional[dict] = None
    metadata: Optional[dict] = Field(default=None, alias="meta_data")


class InvoiceResponse(InvoiceBase):
    """Schema for invoice response."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvoiceDetailResponse(InvoiceResponse):
    """Schema for detailed invoice response with payments."""

    payments: list["PaymentResponse"] = []


# =============================================================================
# Payment Schemas
# =============================================================================


class PaymentBase(BaseModel):
    """Base schema for payment."""

    invoice_id: int
    tenant_id: int
    stripe_payment_intent_id: str
    stripe_charge_id: Optional[str] = None
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    currency: Currency = Currency.usd
    status: PaymentStatus = PaymentStatus.pending
    payment_method_type: Optional[str] = None
    payment_method_details: dict = Field(default_factory=dict)
    receipt_url: Optional[str] = None
    receipt_number: Optional[str] = None
    failure_code: Optional[str] = None
    failure_message: Optional[str] = None
    # Refund
    refunded_at: Optional[datetime] = None
    refund_amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    refund_reason: Optional[str] = None
    stripe_refund_id: Optional[str] = None
    # Dispute / Chargeback
    dispute_id: Optional[str] = None
    dispute_status: Optional[str] = None  # warning_needs_response, warning_under_review, warning_closed, needs_response, under_review, charge_refunded, won, lost
    dispute_reason: Optional[str] = None  # fraudulent, unrecognized, duplicate, subscription_canceled, product_unacceptable, product_not_received, credit_not_processed, general
    dispute_amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    dispute_currency: Optional[Currency] = None
    dispute_initiated_at: Optional[datetime] = None
    dispute_closed_at: Optional[datetime] = None
    dispute_evidence_due_by: Optional[datetime] = None
    dispute_evidence_submitted: bool = False
    processed_at: Optional[datetime] = None


class PaymentCreate(PaymentBase):
    """Schema for creating a payment."""

    pass


class PaymentUpdate(BaseModel):
    """Schema for updating a payment."""

    status: Optional[PaymentStatus] = None
    stripe_charge_id: Optional[str] = None
    payment_method_type: Optional[str] = None
    payment_method_details: Optional[dict] = None
    receipt_url: Optional[str] = None
    receipt_number: Optional[str] = None
    failure_code: Optional[str] = None
    failure_message: Optional[str] = None
    # Refund
    refunded_at: Optional[datetime] = None
    refund_amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    refund_reason: Optional[str] = None
    stripe_refund_id: Optional[str] = None
    # Dispute / Chargeback
    dispute_id: Optional[str] = None
    dispute_status: Optional[str] = None
    dispute_reason: Optional[str] = None
    dispute_amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    dispute_currency: Optional[Currency] = None
    dispute_initiated_at: Optional[datetime] = None
    dispute_closed_at: Optional[datetime] = None
    dispute_evidence_due_by: Optional[datetime] = None
    dispute_evidence_submitted: Optional[bool] = None
    processed_at: Optional[datetime] = None


class PaymentResponse(PaymentBase):
    """Schema for payment response."""

    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# Usage Record Schemas
# =============================================================================


class UsageRecordBase(BaseModel):
    """Base schema for usage record."""

    subscription_id: int
    tenant_id: int
    stripe_subscription_item_id: Optional[str] = None
    metric_name: str = Field(..., min_length=1, max_length=100)
    quantity: int = Field(default=0, ge=0)
    timestamp: datetime
    period_start: datetime
    period_end: datetime
    reference_id: Optional[str] = None
    reference_type: Optional[str] = None


class UsageRecordCreate(UsageRecordBase):
    """Schema for creating a usage record."""

    pass


class UsageRecordResponse(UsageRecordBase):
    """Schema for usage record response."""

    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UsageSummaryResponse(BaseModel):
    """Schema for usage summary per metric."""

    metric_name: str
    total_quantity: int
    period_start: datetime
    period_end: datetime
    records: list[UsageRecordResponse]


# =============================================================================
# Tax Calculation Schemas
# =============================================================================


class TaxRateResponse(BaseModel):
    """Schema for tax rate response."""

    rate: Decimal
    tax_type: str
    country: str
    region: Optional[str] = None
    description: Optional[str] = None


class TaxBreakdownResponse(BaseModel):
    """Schema for tax breakdown response."""

    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    rates: list[TaxRateResponse]
    tax_number: Optional[str] = None


class TaxCalculationRequest(BaseModel):
    """Schema for tax calculation request."""

    subtotal: Decimal = Field(..., gt=0, decimal_places=2)
    tenant_id: int
    tax_rate: Optional[Decimal] = Field(default=None, ge=0, decimal_places=4)
    tax_type: Optional[str] = None
    is_interstate: bool = False  # For Indian GST


class TaxCalculationResponse(BaseModel):
    """Schema for tax calculation response."""

    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    tax_rate: Decimal
    tax_type: str
    tax_country: str
    tax_region: Optional[str] = None
    tax_number: Optional[str] = None
    breakdown: dict


# =============================================================================
# Currency Conversion Schemas
# =============================================================================


class ExchangeRateResponse(BaseModel):
    """Schema for exchange rate response."""

    id: int
    base_currency: Currency
    target_currency: Currency
    rate: Decimal
    source: str
    date: datetime
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ExchangeRateCreate(BaseModel):
    """Schema for creating/updating exchange rate."""

    base_currency: Currency
    target_currency: Currency
    rate: Decimal = Field(..., gt=0, decimal_places=8)
    date: Optional[datetime] = None
    source: str = "manual"


class ConversionRequest(BaseModel):
    """Schema for currency conversion request."""

    amount: Decimal = Field(..., gt=0, decimal_places=2)
    from_currency: Currency
    to_currency: Currency
    date: Optional[datetime] = None


class ConversionResponse(BaseModel):
    """Schema for currency conversion response."""

    from_amount: Decimal
    from_currency: Currency
    to_amount: Decimal
    to_currency: Currency
    rate: Decimal
    rate_date: datetime
    rate_source: str


class InvoiceConversionResponse(BaseModel):
    """Schema for invoice currency conversion response."""

    original_currency: str
    target_currency: str
    conversion_date: str
    subtotal: dict
    tax: dict
    total: dict
    rate: str
    rate_source: str


# =============================================================================
# Stripe Checkout / Portal Schemas
# =============================================================================


class CheckoutSessionCreate(BaseModel):
    """Schema for creating a Stripe checkout session."""

    plan_id: int
    success_url: str
    cancel_url: str
    customer_email: Optional[str] = None
    metadata: dict = Field(default_factory=dict)


class CheckoutSessionResponse(BaseModel):
    """Schema for checkout session response."""

    session_id: str
    url: str
    expires_at: datetime


class BillingPortalCreate(BaseModel):
    """Schema for creating a Stripe billing portal session."""

    return_url: str


class BillingPortalResponse(BaseModel):
    """Schema for billing portal response."""

    url: str


# =============================================================================
# Webhook Schemas
# =============================================================================


class WebhookEventResponse(BaseModel):
    """Schema for webhook event response."""

    id: int
    stripe_event_id: str
    event_type: str
    api_version: Optional[str] = None
    processed: bool
    processed_at: Optional[datetime] = None
    processing_error: Optional[str] = None
    retry_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# Subscription Lifecycle Schemas
# =============================================================================


class SubscriptionActionRequest(BaseModel):
    """Schema for subscription action requests (cancel, pause, resume)."""

    reason: Optional[str] = None
    pause_behavior: Optional[str] = None  # "void" | "keep_as_draft" | "mark_uncollectible"


class SubscriptionCancelRequest(SubscriptionActionRequest):
    """Schema for subscription cancellation."""

    cancel_at_period_end: bool = True


class SubscriptionPauseRequest(SubscriptionActionRequest):
    """Schema for subscription pause."""

    pause_behavior: str = "void"  # void | keep_as_draft | mark_uncollectible


class SubscriptionResumeRequest(BaseModel):
    """Schema for subscription resume."""

    pass


# =============================================================================
# Forward references
# =============================================================================

InvoiceResponse.model_rebuild()
InvoiceDetailResponse.model_rebuild()
PaymentResponse.model_rebuild()
SubscriptionDetailResponse.model_rebuild()
UsageRecordResponse.model_rebuild()