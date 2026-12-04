"""Billing API router."""

from datetime import datetime, timezone
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.config import settings
from core.database import get_db
from apps.auth.dependencies import get_current_user, require_admin
from apps.auth.models import User
from apps.tenant.models import Tenant
from apps.billing.models import (
    BillingPlan,
    Subscription,
    Invoice,
    Payment,
    UsageRecord,
    WebhookEvent,
    BillingInterval,
    Currency,
    InvoiceStatus,
    PaymentStatus,
    SubscriptionStatus,
)
from apps.billing.schemas import (
    BillingPlanCreate,
    BillingPlanUpdate,
    BillingPlanResponse,
    BillingPlanListResponse,
    SubscriptionCreate,
    SubscriptionUpdate,
    SubscriptionResponse,
    SubscriptionDetailResponse,
    SubscriptionCancelRequest,
    SubscriptionPauseRequest,
    SubscriptionResumeRequest,
    InvoiceCreate,
    InvoiceUpdate,
    InvoiceResponse,
    InvoiceDetailResponse,
    PaymentResponse,
    UsageRecordCreate,
    UsageRecordResponse,
    UsageSummaryResponse,
    CheckoutSessionCreate,
    CheckoutSessionResponse,
    BillingPortalCreate,
    BillingPortalResponse,
    WebhookEventResponse,
    TaxCalculationRequest,
    TaxCalculationResponse,
    TaxBreakdownResponse,
    TaxRateResponse,
    ExchangeRateCreate,
    ExchangeRateResponse,
    ConversionRequest,
    ConversionResponse,
    InvoiceConversionResponse,
)
from apps.billing.service import StripeBillingService
from apps.billing.dependencies import get_billing_service
from apps.billing.pdf import pdf_generator
from apps.billing.dunning import DunningService, DunningStage
from apps.billing.tax import tax_service


async def get_dunning_service(
    session: AsyncSession = Depends(get_db),
) -> DunningService:
    return DunningService(session)

router = APIRouter(prefix="/billing", tags=["billing"])


# =============================================================================
# Dependency Helpers
# =============================================================================

async def get_tenant_from_user(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Tenant:
    """Get the tenant for the current user."""
    from sqlalchemy import select
    result = await session.execute(
        select(Tenant).where(Tenant.id == user.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found for user",
        )
    return tenant


async def get_tenant_subscription(
    tenant: Tenant = Depends(get_tenant_from_user),
    session: AsyncSession = Depends(get_db),
) -> Subscription:
    """Get the current tenant's subscription."""
    result = await session.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan))
        .where(Subscription.tenant_id == tenant.id)
    )
    subscription = result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No subscription found for this tenant",
        )
    return subscription


async def get_tenant_active_subscription(
    tenant: Tenant = Depends(get_tenant_from_user),
    session: AsyncSession = Depends(get_db),
) -> Subscription:
    """Get the current tenant's active subscription."""
    subscription = await get_tenant_subscription(tenant, session)
    if subscription.status not in (SubscriptionStatus.active, SubscriptionStatus.trialing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Subscription is {subscription.status.value}, not active",
        )
    return subscription


# =============================================================================
# Billing Plans (Admin)
# =============================================================================

@router.get("/plans", response_model=BillingPlanListResponse)
async def list_plans(
    active_only: bool = True,
    public_only: bool = True,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all billing plans (admin only)."""
    query = select(BillingPlan)
    if active_only:
        query = query.where(BillingPlan.is_active == True)
    if public_only:
        query = query.where(BillingPlan.is_public == True)
    query = query.order_by(BillingPlan.sort_order, BillingPlan.id)

    result = await session.execute(query)
    plans = result.scalars().all()

    return BillingPlanListResponse(
        plans=[BillingPlanResponse.model_validate(p) for p in plans],
        total=len(plans),
    )


@router.post("/plans", response_model=BillingPlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    plan_data: BillingPlanCreate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a new billing plan (admin only)."""
    # Check for duplicate Stripe IDs
    existing = await session.execute(
        select(BillingPlan).where(
            (BillingPlan.stripe_product_id == plan_data.stripe_product_id) |
            (BillingPlan.stripe_price_id == plan_data.stripe_price_id)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Plan with this Stripe product/price ID already exists",
        )

    plan = BillingPlan(**plan_data.model_dump())
    session.add(plan)
    await session.flush()

    return BillingPlanResponse.model_validate(plan)


@router.get("/plans/{plan_id}", response_model=BillingPlanResponse)
async def get_plan(
    plan_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Get a billing plan by ID (admin only)."""
    result = await session.execute(
        select(BillingPlan).where(BillingPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    return BillingPlanResponse.model_validate(plan)


@router.patch("/plans/{plan_id}", response_model=BillingPlanResponse)
async def update_plan(
    plan_id: int,
    plan_data: BillingPlanUpdate,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update a billing plan (admin only)."""
    result = await session.execute(
        select(BillingPlan).where(BillingPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    update_data = plan_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(plan, key, value)

    await session.flush()
    return BillingPlanResponse.model_validate(plan)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(
    plan_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete a billing plan (admin only)."""
    result = await session.execute(
        select(BillingPlan).where(BillingPlan.id == plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    # Check if plan is in use
    subs_result = await session.execute(
        select(Subscription).where(Subscription.plan_id == plan_id).limit(1)
    )
    if subs_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete plan with active subscriptions",
        )

    await session.delete(plan)
    await session.flush()


@router.post("/plans/sync", response_model=BillingPlanListResponse)
async def sync_plans_from_stripe(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Sync billing plans from Stripe (admin only)."""
    plans = await billing_service.sync_plans_from_stripe()
    return BillingPlanListResponse(
        plans=[BillingPlanResponse.model_validate(p) for p in plans],
        total=len(plans),
    )


# =============================================================================
# Subscription (Tenant)
# =============================================================================

@router.get("/subscription", response_model=SubscriptionDetailResponse)
async def get_my_subscription(
    subscription: Subscription = Depends(get_tenant_subscription),
):
    """Get current tenant's subscription details."""
    return SubscriptionDetailResponse.model_validate(subscription)


@router.post("/subscription/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    checkout_data: CheckoutSessionCreate,
    tenant: Tenant = Depends(get_tenant_from_user),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Create a Stripe checkout session for subscription."""
    # Get the plan
    result = await session.execute(
        select(BillingPlan).where(BillingPlan.id == checkout_data.plan_id)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    if not plan.is_active or not plan.is_public:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Plan is not available for purchase",
        )

    # Create checkout session
    stripe_session = await billing_service.create_checkout_session(
        tenant=tenant,
        user=user,
        plan=plan,
        success_url=checkout_data.success_url,
        cancel_url=checkout_data.cancel_url,
        metadata=checkout_data.metadata,
    )

    return CheckoutSessionResponse(
        session_id=stripe_session.id,
        url=stripe_session.url,
        expires_at=datetime.fromtimestamp(stripe_session.expires_at, tz=timezone.utc),
    )


@router.post("/subscription/portal", response_model=BillingPortalResponse)
async def create_billing_portal(
    portal_data: BillingPortalCreate,
    tenant: Tenant = Depends(get_tenant_from_user),
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Create a Stripe billing portal session."""
    stripe_session = await billing_service.create_billing_portal_session(
        tenant=tenant,
        return_url=portal_data.return_url,
    )

    return BillingPortalResponse(url=stripe_session.url)


@router.post("/subscription/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(
    cancel_data: SubscriptionCancelRequest,
    subscription: Subscription = Depends(get_tenant_active_subscription),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Cancel current subscription."""
    subscription = await billing_service.cancel_subscription(
        subscription=subscription,
        reason=cancel_data.reason,
        cancel_at_period_end=cancel_data.cancel_at_period_end,
    )
    return SubscriptionResponse.model_validate(subscription)


@router.post("/subscription/pause", response_model=SubscriptionResponse)
async def pause_subscription(
    pause_data: SubscriptionPauseRequest,
    subscription: Subscription = Depends(get_tenant_active_subscription),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Pause current subscription."""
    subscription = await billing_service.pause_subscription(
        subscription=subscription,
        behavior=pause_data.pause_behavior,
    )
    return SubscriptionResponse.model_validate(subscription)


@router.post("/subscription/resume", response_model=SubscriptionResponse)
async def resume_subscription(
    subscription: Subscription = Depends(get_tenant_subscription),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Resume a paused subscription."""
    if subscription.status != SubscriptionStatus.paused:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Subscription is not paused",
        )
    subscription = await billing_service.resume_subscription(subscription)
    return SubscriptionResponse.model_validate(subscription)


@router.post("/subscription/change-plan", response_model=SubscriptionResponse)
async def change_subscription_plan(
    plan_id: int,
    subscription: Subscription = Depends(get_tenant_active_subscription),
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Change subscription to a different plan."""
    result = await session.execute(
        select(BillingPlan).where(BillingPlan.id == plan_id)
    )
    new_plan = result.scalar_one_or_none()
    if not new_plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )
    if not new_plan.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Plan is not active",
        )

    subscription = await billing_service.update_subscription_plan(subscription, new_plan)
    return SubscriptionResponse.model_validate(subscription)


# =============================================================================
# Invoices
# =============================================================================

@router.get("/invoices", response_model=list[InvoiceResponse])
async def list_invoices(
    limit: int = 50,
    offset: int = 0,
    status_filter: Optional[InvoiceStatus] = None,
    subscription: Subscription = Depends(get_tenant_subscription),
    session: AsyncSession = Depends(get_db),
):
    """List invoices for current tenant's subscription."""
    query = select(Invoice).where(Invoice.subscription_id == subscription.id)
    if status_filter:
        query = query.where(Invoice.status == status_filter)
    query = query.order_by(Invoice.invoice_date.desc()).limit(limit).offset(offset)

    result = await session.execute(query)
    invoices = result.scalars().all()

    return [InvoiceResponse.model_validate(inv) for inv in invoices]


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse)
async def get_invoice(
    invoice_id: int,
    subscription: Subscription = Depends(get_tenant_subscription),
    session: AsyncSession = Depends(get_db),
):
    """Get invoice details with payments."""
    result = await session.execute(
        select(Invoice)
        .options(selectinload(Invoice.payments))
        .where(
            Invoice.id == invoice_id,
            Invoice.subscription_id == subscription.id,
        )
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    return InvoiceDetailResponse.model_validate(invoice)


@router.get("/invoices/{invoice_id}/pdf")
async def get_invoice_pdf(
    invoice_id: int,
    subscription: Subscription = Depends(get_tenant_subscription),
    session: AsyncSession = Depends(get_db),
):
    """Download invoice as PDF."""
    result = await session.execute(
        select(Invoice)
        .options(selectinload(Invoice.subscription).selectinload(Subscription.plan))
        .where(
            Invoice.id == invoice_id,
            Invoice.subscription_id == subscription.id,
        )
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    # Get tenant info
    from apps.tenant.models import Tenant
    tenant_result = await session.execute(
        select(Tenant).where(Tenant.id == subscription.tenant_id)
    )
    tenant = tenant_result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    plan = subscription.plan

    try:
        pdf_bytes = pdf_generator.generate_pdf(invoice, tenant, plan)

        filename = f"invoice-{invoice.number.replace('/', '-')}.pdf"

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(e),
        )


# =============================================================================
# Dunning Management (Admin)
# =============================================================================

@router.get("/admin/dunning/invoices")
async def list_dunning_invoices(
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all invoices currently in dunning (admin only)."""
    from sqlalchemy import select, and_
    from apps.billing.models import Invoice, InvoiceStatus

    result = await session.execute(
        select(Invoice)
        .where(
            and_(
                Invoice.dunning_stage > 0,
                Invoice.status == InvoiceStatus.open,
            )
        )
        .order_by(Invoice.dunning_stage.desc(), Invoice.next_payment_attempt)
        .limit(limit)
        .offset(offset)
    )
    invoices = result.scalars().all()

    return [{
        "id": inv.id,
        "number": inv.number,
        "tenant_id": inv.tenant_id,
        "subscription_id": inv.subscription_id,
        "total": str(inv.total),
        "currency": inv.currency.value,
        "dunning_stage": inv.dunning_stage,
        "dunning_started_at": inv.dunning_started_at,
        "grace_period_ends_at": inv.grace_period_ends_at,
        "next_payment_attempt": inv.next_payment_attempt,
        "attempt_count": inv.attempt_count,
        "status": inv.status.value,
        "due_date": inv.due_date,
    } for inv in invoices]


@router.post("/admin/dunning/process", response_model=None)
async def process_dunning_cycle(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    dunning_service: DunningService = Depends(get_dunning_service),
) -> dict:
    """Manually trigger a dunning cycle (admin only)."""
    results = await dunning_service.process_dunning_cycle()
    return results


@router.post("/admin/dunning/invoices/{invoice_id}/retry")
async def retry_invoice_payment(
    invoice_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Manually retry payment for an invoice in dunning (admin only)."""
    from sqlalchemy import select
    from apps.billing.models import Invoice, InvoiceStatus

    result = await session.execute(
        select(Invoice).where(Invoice.id == invoice_id)
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    if invoice.status != InvoiceStatus.open:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invoice is {invoice.status.value}, cannot retry",
        )

    # Reset next attempt to now
    invoice.next_payment_attempt = datetime.now(timezone.utc)
    await session.flush()

    return {
        "success": True,
        "invoice_id": invoice_id,
        "next_payment_attempt": invoice.next_payment_attempt,
    }


@router.post("/admin/dunning/invoices/{invoice_id}/resolve")
async def resolve_dunning_manually(
    invoice_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    dunning_service: DunningService = Depends(get_dunning_service),
):
    """Manually resolve dunning for an invoice (mark as paid) (admin only)."""
    from sqlalchemy import select
    from apps.billing.models import Invoice

    result = await session.execute(
        select(Invoice).where(Invoice.id == invoice_id)
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    await dunning_service.resolve_dunning(invoice)
    await session.flush()

    return {
        "success": True,
        "invoice_id": invoice_id,
        "status": invoice.status.value,
    }


# =============================================================================
# Usage Metering
# =============================================================================

@router.post("/usage", response_model=UsageRecordResponse)
async def record_usage(
    usage_data: UsageRecordCreate,
    subscription: Subscription = Depends(get_tenant_active_subscription),
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Record usage for metered billing."""
    usage = await billing_service.record_usage(
        subscription=subscription,
        metric_name=usage_data.metric_name,
        quantity=usage_data.quantity,
        timestamp=usage_data.timestamp,
        reference_id=usage_data.reference_id,
        reference_type=usage_data.reference_type,
    )
    return UsageRecordResponse.model_validate(usage)


from typing import Dict

@router.get("/usage/summary", response_model=Dict[str, int])
async def get_usage_summary(
    period_start: Optional[datetime] = None,
    period_end: Optional[datetime] = None,
    subscription: Subscription = Depends(get_tenant_active_subscription),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Get usage summary for current billing period."""
    # Default to current period
    if not period_start:
        period_start = subscription.current_period_start or datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if not period_end:
        period_end = subscription.current_period_end or datetime.now(timezone.utc)

    return await billing_service.get_usage_summary(subscription, period_start, period_end)


# =============================================================================
# Tax Calculation
# =============================================================================

@router.post("/tax/calculate", response_model=TaxCalculationResponse)
async def calculate_tax(
    tax_request: TaxCalculationRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Calculate tax for a given subtotal and tenant (admin only)."""
    result = await session.execute(
        select(Tenant).where(Tenant.id == tax_request.tenant_id)
    )
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    tax_result = await tax_service.calculate_tax(
        subtotal=tax_request.subtotal,
        tenant=tenant,
        tax_rate=tax_request.tax_rate,
        tax_type=tax_request.tax_type,
        is_interstate=tax_request.is_interstate,
    )

    return TaxCalculationResponse(
        subtotal=tax_request.subtotal,
        tax_amount=Decimal(tax_result["tax_amount"]),
        total=Decimal(tax_result["total"]),
        tax_rate=Decimal(tax_result["tax_rate"]),
        tax_type=tax_result["tax_type"],
        tax_country=tax_result["tax_country"],
        tax_region=tax_result["tax_region"],
        tax_number=tax_result["tax_number"],
        breakdown=tax_result["breakdown"],
    )


@router.get("/tax/rates/{country_code}", response_model=list[TaxRateResponse])
async def get_tax_rates(
    country_code: str,
    region: Optional[str] = None,
    current_user: User = Depends(require_admin),
):
    """Get default tax rates for a country (admin only)."""
    from apps.billing.tax import DEFAULT_TAX_RATES
    rates = DEFAULT_TAX_RATES.get(country_code.upper(), [])

    if region:
        rates = [r for r in rates if r.region and region in r.region.split(",")]

    return [
        TaxRateResponse(
            rate=r.rate,
            tax_type=r.tax_type,
            country=r.country,
            region=r.region,
            description=r.description,
        )
        for r in rates
    ]


# =============================================================================
# Currency Conversion (Admin)
# =============================================================================

@router.post("/currency/convert", response_model=ConversionResponse)
async def convert_currency(
    conversion: ConversionRequest,
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Convert amount between currencies (admin only)."""
    result = await billing_service.convert_currency(
        amount=conversion.amount,
        from_currency=conversion.from_currency,
        to_currency=conversion.to_currency,
        date=conversion.date,
    )

    return ConversionResponse(
        from_amount=Decimal(result["from_amount"]),
        from_currency=Currency(result["from_currency"]),
        to_amount=Decimal(result["to_amount"]),
        to_currency=Currency(result["to_currency"]),
        rate=Decimal(result["rate"]),
        rate_date=datetime.fromisoformat(result["rate_date"]),
        rate_source=result["rate_source"],
    )


@router.get("/currency/invoices/{invoice_id}/convert", response_model=InvoiceConversionResponse)
async def convert_invoice_currency(
    invoice_id: int,
    target_currency: Currency,
    date: Optional[datetime] = None,
    subscription: Subscription = Depends(get_tenant_subscription),
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Convert invoice amounts to another currency (tenant or admin)."""
    result = await session.execute(
        select(Invoice).where(
            Invoice.id == invoice_id,
            Invoice.subscription_id == subscription.id,
        )
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invoice not found",
        )

    conversion = await billing_service.convert_invoice_amounts(
        invoice=invoice,
        target_currency=target_currency,
        date=date,
    )

    return InvoiceConversionResponse(
        original_currency=conversion["original_currency"],
        target_currency=conversion["target_currency"],
        conversion_date=conversion["conversion_date"],
        subtotal=conversion["subtotal"],
        tax=conversion["tax"],
        total=conversion["total"],
        rate=conversion["rate"],
        rate_source=conversion["rate_source"],
    )


@router.post("/currency/rates", response_model=ExchangeRateResponse)
async def set_exchange_rate(
    rate_data: ExchangeRateCreate,
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Set or update an exchange rate (admin only)."""
    result = await billing_service.set_exchange_rate(
        base_currency=rate_data.base_currency,
        target_currency=rate_data.target_currency,
        rate=rate_data.rate,
        date=rate_data.date,
        source=rate_data.source,
    )

    return ExchangeRateResponse(
        id=result["id"],
        base_currency=Currency(result["base_currency"]),
        target_currency=Currency(result["target_currency"]),
        rate=Decimal(result["rate"]),
        source=result["source"],
        date=datetime.fromisoformat(result["date"]),
        is_active=result["is_active"],
        created_at=datetime.now(timezone.utc),  # Will be set by DB
        updated_at=datetime.now(timezone.utc),
    )


@router.get("/currency/rates", response_model=list[ExchangeRateResponse])
async def get_latest_exchange_rates(
    base_currency: Currency = Currency.usd,
    limit: int = 50,
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Get latest exchange rates for a base currency (admin only)."""
    rates = await billing_service.get_latest_exchange_rates(base_currency, limit)

    return [
        ExchangeRateResponse(
            id=r["id"],
            base_currency=Currency(r["base_currency"]),
            target_currency=Currency(r["target_currency"]),
            rate=Decimal(r["rate"]),
            source=r["source"],
            date=datetime.fromisoformat(r["date"]),
            is_active=r["is_active"],
            created_at=datetime.now(timezone.utc),  # Placeholder
            updated_at=datetime.now(timezone.utc),
        )
        for r in rates
    ]


# =============================================================================
# Webhooks (Public - Stripe callbacks)
# =============================================================================

@router.post("/webhooks/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Handle Stripe webhook events."""
    # Get the webhook secret from provider settings
    # For now, use the config value
    webhook_secret = settings.stripe_webhook_secret

    if not webhook_secret:
        # In development, allow without signature verification
        if settings.debug:
            webhook_secret = None
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Stripe webhook secret not configured",
            )

    # Get request body and signature
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    client_ip = request.client.host if request.client else None

    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(
                payload, sig_header, webhook_secret
            )
        else:
            # No verification in dev
            import json
            event = stripe.Event.construct_from(json.loads(payload), stripe.Event)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook signature",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Webhook error: {str(e)}",
        )

    # Log the event
    webhook_event = await billing_service.log_webhook_event(
        event=event,
        request_ip=client_ip,
        request_signature=sig_header,
    )

    # Process the event
    await billing_service.process_webhook_event(webhook_event)

    return {"received": True}


# =============================================================================
# Admin: Webhook Events
# =============================================================================

@router.get("/webhooks/events", response_model=list[WebhookEventResponse])
async def list_webhook_events(
    limit: int = 100,
    offset: int = 0,
    processed: Optional[bool] = None,
    event_type: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List webhook events (admin only)."""
    query = select(WebhookEvent).order_by(WebhookEvent.created_at.desc()).limit(limit).offset(offset)

    if processed is not None:
        query = query.where(WebhookEvent.processed == processed)
    if event_type:
        query = query.where(WebhookEvent.event_type.ilike(f"%{event_type}%"))

    result = await session.execute(query)
    events = result.scalars().all()

    return [WebhookEventResponse.model_validate(e) for e in events]


@router.post("/webhooks/events/{event_id}/retry")
async def retry_webhook_event(
    event_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Retry processing a failed webhook event (admin only)."""
    result = await session.execute(
        select(WebhookEvent).where(WebhookEvent.id == event_id)
    )
    webhook_event = result.scalar_one_or_none()
    if not webhook_event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook event not found",
        )

    webhook_event.processing_error = None
    webhook_event.retry_count = 0
    webhook_event.processed = False
    await session.flush()

    success = await billing_service.process_webhook_event(webhook_event)

    return {"success": success, "event_id": event_id}


# =============================================================================
# Admin: All Subscriptions
# =============================================================================

@router.get("/admin/subscriptions", response_model=list[SubscriptionDetailResponse])
async def list_all_subscriptions(
    status_filter: Optional[SubscriptionStatus] = None,
    tenant_id: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all subscriptions across tenants (admin only)."""
    query = select(Subscription).options(selectinload(Subscription.plan)).order_by(Subscription.created_at.desc()).limit(limit).offset(offset)

    if status_filter:
        query = query.where(Subscription.status == status_filter)
    if tenant_id:
        query = query.where(Subscription.tenant_id == tenant_id)

    result = await session.execute(query)
    subscriptions = result.scalars().all()

    return [SubscriptionDetailResponse.model_validate(s) for s in subscriptions]


@router.get("/admin/subscriptions/{subscription_id}", response_model=SubscriptionDetailResponse)
async def get_admin_subscription(
    subscription_id: int,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Get any subscription by ID (admin only)."""
    result = await session.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan), selectinload(Subscription.invoices))
        .where(Subscription.id == subscription_id)
    )
    subscription = result.scalar_one_or_none()
    if not subscription:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found",
        )

    return SubscriptionDetailResponse.model_validate(subscription)


# =============================================================================
# Admin: All Invoices
# =============================================================================

@router.get("/admin/invoices", response_model=list[InvoiceResponse])
async def list_all_invoices(
    status_filter: Optional[InvoiceStatus] = None,
    tenant_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all invoices across tenants (admin only)."""
    query = select(Invoice).order_by(Invoice.invoice_date.desc()).limit(limit).offset(offset)

    if status_filter:
        query = query.where(Invoice.status == status_filter)
    if tenant_id:
        query = query.where(Invoice.tenant_id == tenant_id)

    result = await session.execute(query)
    invoices = result.scalars().all()

    return [InvoiceResponse.model_validate(inv) for inv in invoices]


# =============================================================================
# Refund & Dispute Management (Admin)
# =============================================================================

@router.get("/admin/refunds")
async def list_refunds(
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all refunded payments (admin only)."""
    result = await session.execute(
        select(Payment)
        .where(Payment.refunded_at.is_not(None))
        .order_by(Payment.refunded_at.desc())
        .limit(limit)
        .offset(offset)
    )
    payments = result.scalars().all()

    return [{
        "id": p.id,
        "invoice_id": p.invoice_id,
        "tenant_id": p.tenant_id,
        "stripe_payment_intent_id": p.stripe_payment_intent_id,
        "stripe_charge_id": p.stripe_charge_id,
        "stripe_refund_id": p.stripe_refund_id,
        "amount": str(p.amount),
        "currency": p.currency.value,
        "refund_amount": str(p.refund_amount) if p.refund_amount else None,
        "refund_reason": p.refund_reason,
        "refunded_at": p.refunded_at,
        "status": p.status.value,
    } for p in payments]


@router.get("/admin/disputes")
async def list_disputes(
    limit: int = 50,
    offset: int = 0,
    status_filter: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all disputes/chargebacks (admin only)."""
    from sqlalchemy import select
    query = select(Payment).where(Payment.dispute_id.is_not(None)).order_by(Payment.dispute_initiated_at.desc()).limit(limit).offset(offset)

    if status_filter:
        query = query.where(Payment.dispute_status == status_filter)

    result = await session.execute(query)
    payments = result.scalars().all()

    return [{
        "id": p.id,
        "invoice_id": p.invoice_id,
        "tenant_id": p.tenant_id,
        "stripe_payment_intent_id": p.stripe_payment_intent_id,
        "dispute_id": p.dispute_id,
        "dispute_status": p.dispute_status,
        "dispute_reason": p.dispute_reason,
        "dispute_amount": str(p.dispute_amount) if p.dispute_amount else None,
        "dispute_currency": p.dispute_currency.value if p.dispute_currency else None,
        "dispute_initiated_at": p.dispute_initiated_at,
        "dispute_closed_at": p.dispute_closed_at,
        "dispute_evidence_due_by": p.dispute_evidence_due_by,
        "dispute_evidence_submitted": p.dispute_evidence_submitted,
        "amount": str(p.amount),
        "currency": p.currency.value,
        "status": p.status.value,
    } for p in payments]


@router.post("/admin/disputes/{payment_id}/evidence")
async def submit_dispute_evidence(
    payment_id: int,
    evidence_files: list[str],  # List of file IDs or URLs
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Submit evidence for a dispute (admin only)."""
    result = await session.execute(
        select(Payment).where(Payment.id == payment_id)
    )
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )

    if not payment.dispute_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No dispute associated with this payment",
        )

    # TODO: Submit evidence to Stripe
    # This would require integrating with Stripe's dispute evidence API
    # For now, just mark as submitted locally
    payment.dispute_evidence_submitted = True
    payment.meta_data = {**(payment.meta_data or {}), "evidence_submitted_at": datetime.now(timezone.utc).isoformat(), "evidence_files": evidence_files}
    await session.flush()

    return {
        "success": True,
        "payment_id": payment_id,
        "dispute_evidence_submitted": True,
    }


@router.post("/admin/refunds/{payment_id}/process")
async def process_refund(
    payment_id: int,
    amount: Optional[int] = None,  # Amount in cents, None = full refund
    reason: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
    billing_service: StripeBillingService = Depends(get_billing_service),
):
    """Process a refund for a payment (admin only)."""
    result = await session.execute(
        select(Payment).where(Payment.id == payment_id)
    )
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )

    if payment.status != PaymentStatus.succeeded:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment is {payment.status.value}, cannot refund",
        )

    if payment.refunded_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment already refunded",
        )

    # Process refund via Stripe
    try:
        refund_params = {
            "payment_intent": payment.stripe_payment_intent_id,
            "reason": reason or "requested_by_customer",
        }
        if amount:
            refund_params["amount"] = amount

        refund = billing_service.stripe.refunds.create(**refund_params)

        # Update local payment record
        payment.refunded_at = datetime.now(timezone.utc)
        payment.refund_amount = Decimal(refund.amount) / 100
        payment.refund_reason = reason
        payment.stripe_refund_id = refund.id
        payment.status = PaymentStatus.succeeded  # Refund doesn't change payment status to failed

        await session.flush()

        return {
            "success": True,
            "payment_id": payment_id,
            "stripe_refund_id": refund.id,
            "refund_amount": str(payment.refund_amount),
        }

    except stripe.error.StripeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stripe error: {str(e)}",
        )


# =============================================================================
# Stripe import (placed here to avoid circular imports)
# =============================================================================

import stripe