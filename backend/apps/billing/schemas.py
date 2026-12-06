"""Pydantic schemas for billing API."""

from datetime import datetime
from decimal import Decimal

from apps.billing.models import (
    BillingInterval,
    Currency,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator

# =============================================================================
# Billing Plan Schemas
# =============================================================================


class BillingPlanBase(BaseModel):
    """Base schema for billing plan."""

    stripe_product_id: str = Field(..., min_length=1, max_length=100)
    stripe_price_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    amount: Decimal = Field(..., ge=0, decimal_places=2)
    currency: Currency = Currency.usd
    interval: BillingInterval
    interval_count: int = Field(default=1, ge=1)
    features: dict = Field(default_factory=dict)
    is_active: bool = True
    is_public: bool = True
    sort_order: int = 0
    trial_period_days: int | None = Field(default=None, ge=0)


class BillingPlanCreate(BillingPlanBase):
    """Schema for creating a billing plan."""



class BillingPlanUpdate(BaseModel):
    """Schema for updating a billing plan."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    currency: Currency | None = None
    interval: BillingInterval | None = None
    interval_count: int | None = Field(default=None, ge=1)
    features: dict | None = None
    is_active: bool | None = None
    is_public: bool | None = None
    sort_order: int | None = None
    trial_period_days: int | None = Field(default=None, ge=0)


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
    stripe_subscription_id: str | None = None
    stripe_customer_id: str | None = None
    stripe_price_id: str | None = None
    status: SubscriptionStatus = SubscriptionStatus.incomplete
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    trial_start: datetime | None = None
    trial_end: datetime | None = None
    cancel_at_period_end: bool = False
    cancellation_reason: str | None = None
    paused_at: datetime | None = None
    pause_collection_behavior: str | None = None
    metadata: dict = Field(default_factory=dict, alias="meta_data")


class SubscriptionCreate(SubscriptionBase):
    """Schema for creating a subscription."""



class SubscriptionUpdate(BaseModel):
    """Schema for updating a subscription."""

    plan_id: int | None = None
    status: SubscriptionStatus | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    trial_start: datetime | None = None
    trial_end: datetime | None = None
    cancel_at_period_end: bool | None = None
    cancellation_reason: str | None = None
    paused_at: datetime | None = None
    pause_collection_behavior: str | None = None
    metadata: dict | None = Field(default=None, alias="meta_data")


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
    days_until_renewal: int | None = None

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

    plan: BillingPlanResponse | None = None
    invoices: list["InvoiceResponse"] = []


# =============================================================================
# Invoice Schemas
# =============================================================================


class InvoiceBase(BaseModel):
    """Base schema for invoice."""

    subscription_id: int
    tenant_id: int
    stripe_invoice_id: str | None = None
    stripe_payment_intent_id: str | None = None
    number: str = Field(..., min_length=1, max_length=50)
    status: InvoiceStatus = InvoiceStatus.draft
    subtotal: Decimal = Field(default=0, ge=0, decimal_places=2)
    tax: Decimal = Field(default=0, ge=0, decimal_places=2)
    total: Decimal = Field(default=0, ge=0, decimal_places=2)
    currency: Currency = Currency.usd
    period_start: datetime
    period_end: datetime
    invoice_date: datetime
    due_date: datetime | None = None
    paid_at: datetime | None = None
    voided_at: datetime | None = None
    pdf_url: str | None = None
    hosted_invoice_url: str | None = None
    attempt_count: int = 0
    next_payment_attempt: datetime | None = None
    # Tax fields
    tax_rate: Decimal | None = Field(default=None, ge=0, decimal_places=4)
    tax_type: str | None = None
    tax_number: str | None = None
    tax_country: str | None = None
    tax_region: str | None = None
    tax_breakdown: dict = Field(default_factory=dict)
    metadata: dict = Field(default_factory=dict, alias="meta_data")


class InvoiceCreate(InvoiceBase):
    """Schema for creating an invoice."""



class InvoiceUpdate(BaseModel):
    """Schema for updating an invoice."""

    status: InvoiceStatus | None = None
    subtotal: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    tax: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    total: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    due_date: datetime | None = None
    paid_at: datetime | None = None
    voided_at: datetime | None = None
    pdf_url: str | None = None
    hosted_invoice_url: str | None = None
    attempt_count: int | None = None
    next_payment_attempt: datetime | None = None
    # Tax fields
    tax_rate: Decimal | None = Field(default=None, ge=0, decimal_places=4)
    tax_type: str | None = None
    tax_number: str | None = None
    tax_country: str | None = None
    tax_region: str | None = None
    tax_breakdown: dict | None = None
    metadata: dict | None = Field(default=None, alias="meta_data")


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
    stripe_charge_id: str | None = None
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    currency: Currency = Currency.usd
    status: PaymentStatus = PaymentStatus.pending
    payment_method_type: str | None = None
    payment_method_details: dict = Field(default_factory=dict)
    receipt_url: str | None = None
    receipt_number: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    # Refund
    refunded_at: datetime | None = None
    refund_amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    refund_reason: str | None = None
    stripe_refund_id: str | None = None
    # Dispute / Chargeback
    dispute_id: str | None = None
    dispute_status: str | None = None
    # dispute_status values: warning_needs_response, warning_under_review,
    # warning_closed, needs_response, under_review, charge_refunded, won, lost
    dispute_reason: str | None = None
    # dispute_reason values: fraudulent, unrecognized, duplicate,
    # subscription_canceled, product_unacceptable, product_not_received,
    # credit_not_processed, general
    dispute_amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    dispute_currency: Currency | None = None
    dispute_initiated_at: datetime | None = None
    dispute_closed_at: datetime | None = None
    dispute_evidence_due_by: datetime | None = None
    dispute_evidence_submitted: bool = False
    processed_at: datetime | None = None


class PaymentCreate(PaymentBase):
    """Schema for creating a payment."""



class PaymentUpdate(BaseModel):
    """Schema for updating a payment."""

    status: PaymentStatus | None = None
    stripe_charge_id: str | None = None
    payment_method_type: str | None = None
    payment_method_details: dict | None = None
    receipt_url: str | None = None
    receipt_number: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    # Refund
    refunded_at: datetime | None = None
    refund_amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    refund_reason: str | None = None
    stripe_refund_id: str | None = None
    # Dispute / Chargeback
    dispute_id: str | None = None
    dispute_status: str | None = None
    dispute_reason: str | None = None
    dispute_amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    dispute_currency: Currency | None = None
    dispute_initiated_at: datetime | None = None
    dispute_closed_at: datetime | None = None
    dispute_evidence_due_by: datetime | None = None
    dispute_evidence_submitted: bool | None = None
    processed_at: datetime | None = None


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
    stripe_subscription_item_id: str | None = None
    metric_name: str = Field(..., min_length=1, max_length=100)
    quantity: int = Field(default=0, ge=0)
    timestamp: datetime
    period_start: datetime
    period_end: datetime
    reference_id: str | None = None
    reference_type: str | None = None


class UsageRecordCreate(UsageRecordBase):
    """Schema for creating a usage record."""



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
    region: str | None = None
    description: str | None = None


class TaxBreakdownResponse(BaseModel):
    """Schema for tax breakdown response."""

    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    rates: list[TaxRateResponse]
    tax_number: str | None = None


class TaxCalculationRequest(BaseModel):
    """Schema for tax calculation request."""

    subtotal: Decimal = Field(..., gt=0, decimal_places=2)
    tenant_id: int
    tax_rate: Decimal | None = Field(default=None, ge=0, decimal_places=4)
    tax_type: str | None = None
    is_interstate: bool = False  # For Indian GST


class TaxCalculationResponse(BaseModel):
    """Schema for tax calculation response."""

    subtotal: Decimal
    tax_amount: Decimal
    total: Decimal
    tax_rate: Decimal
    tax_type: str
    tax_country: str
    tax_region: str | None = None
    tax_number: str | None = None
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
    date: datetime | None = None
    source: str = "manual"


class ConversionRequest(BaseModel):
    """Schema for currency conversion request."""

    amount: Decimal = Field(..., gt=0, decimal_places=2)
    from_currency: Currency
    to_currency: Currency
    date: datetime | None = None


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
    customer_email: str | None = None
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
    api_version: str | None = None
    processed: bool
    processed_at: datetime | None = None
    processing_error: str | None = None
    retry_count: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# Subscription Lifecycle Schemas
# =============================================================================


class SubscriptionActionRequest(BaseModel):
    """Schema for subscription action requests (cancel, pause, resume)."""

    reason: str | None = None
    pause_behavior: str | None = None  # "void" | "keep_as_draft" | "mark_uncollectible"


class SubscriptionCancelRequest(SubscriptionActionRequest):
    """Schema for subscription cancellation."""

    cancel_at_period_end: bool = True


class SubscriptionPauseRequest(SubscriptionActionRequest):
    """Schema for subscription pause."""

    pause_behavior: str = "void"  # void | keep_as_draft | mark_uncollectible


class SubscriptionResumeRequest(BaseModel):
    """Schema for subscription resume."""



# =============================================================================
# Forward references
# =============================================================================

InvoiceResponse.model_rebuild()
InvoiceDetailResponse.model_rebuild()
PaymentResponse.model_rebuild()
SubscriptionDetailResponse.model_rebuild()
UsageRecordResponse.model_rebuild()
