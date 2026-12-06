"""Stripe billing service for subscriptions, invoices, payments, and webhooks."""

import json
import logging
from datetime import UTC, datetime
from decimal import Decimal

import stripe
from apps.auth.models import User
from apps.billing.currency import CurrencyService
from apps.billing.dunning import DunningService
from apps.billing.models import (
    BillingInterval,
    BillingPlan,
    Currency,
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentStatus,
    Subscription,
    SubscriptionStatus,
    UsageRecord,
    WebhookEvent,
)
from apps.billing.tax import DEFAULT_TAX_RATES, tax_service
from apps.email.service import EmailService
from apps.tenant.models import Tenant
from core.config import settings
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from stripe import Event as StripeEvent
from stripe import Invoice as StripeInvoice
from stripe import PaymentIntent as StripePaymentIntent
from stripe import Subscription as StripeSubscription
from stripe.billing_portal import Session as StripePortalSession
from stripe.checkout import Session as StripeCheckoutSession

logger = logging.getLogger(__name__)


class StripeBillingService:
    """Service for Stripe billing operations."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self._stripe_client: stripe.StripeClient | None = None

    @property
    def stripe(self) -> stripe.StripeClient:
        """Get or create Stripe client."""
        if self._stripe_client is None:
            # Try to get API key from provider settings first
            api_key = settings.stripe_secret_key
            if not api_key:
                raise ValueError("Stripe secret key not configured")
            self._stripe_client = stripe.StripeClient(api_key)
        return self._stripe_client

    # =============================================================================
    # Customer Management
    # =============================================================================

    async def get_or_create_stripe_customer(
        self, tenant: Tenant, user: User
    ) -> str:
        """Get existing Stripe customer ID or create new one."""
        # Check if tenant already has a subscription with customer ID
        result = await self.session.execute(
            select(Subscription).where(Subscription.tenant_id == tenant.id)
        )
        subscription = result.scalar_one_or_none()

        if subscription and subscription.stripe_customer_id:
            return subscription.stripe_customer_id

        # Create new Stripe customer
        customer = self.stripe.customers.create(
            email=user.email,
            name=user.name or tenant.name,
            metadata={
                "tenant_id": str(tenant.id),
                "user_id": str(user.id),
            },
        )

        return customer.id

    # =============================================================================
    # Billing Plan Management
    # =============================================================================

    async def sync_plans_from_stripe(self) -> list[BillingPlan]:
        """Sync billing plans from Stripe Products/Prices."""
        plans = []

        # List all active prices
        prices = self.stripe.prices.list(active=True, limit=100, expand=["data.product"])

        for price in prices.data:
            product = price.product
            if not product or not product.active:
                continue

            # Check if plan already exists
            result = await self.session.execute(
                select(BillingPlan).where(BillingPlan.stripe_price_id == price.id)
            )
            plan = result.scalar_one_or_none()

            if not plan:
                plan = BillingPlan(
                    stripe_product_id=product.id,
                    stripe_price_id=price.id,
                )
                self.session.add(plan)

            # Update plan details
            plan.name = product.name or price.nickname or "Unnamed Plan"
            plan.description = product.description
            plan.amount = Decimal(price.unit_amount or 0) / 100
            plan.currency = Currency(price.currency.upper())
            plan.interval = (
                BillingInterval(price.recurring.interval)
                if price.recurring
                else BillingInterval.month
            )
            plan.interval_count = (
                price.recurring.interval_count if price.recurring else 1
            )
            plan.features = (
                product.metadata.get("features", {}) if product.metadata else {}
            )
            plan.is_active = product.active
            plan.is_public = (
                product.metadata.get("is_public", "true").lower() == "true"
                if product.metadata
                else True
            )
            plan.sort_order = (
                int(product.metadata.get("sort_order", "0"))
                if product.metadata
                else 0
            )
            plan.trial_period_days = (
                product.metadata.get("trial_period_days") if product.metadata else None
            )

            plans.append(plan)

        await self.session.flush()
        return plans

    async def create_plan_locally(self, plan_data: dict) -> BillingPlan:
        """Create a billing plan locally (without Stripe sync)."""
        plan = BillingPlan(**plan_data)
        self.session.add(plan)
        await self.session.flush()
        return plan

    # =============================================================================
    # Subscription Management
    # =============================================================================

    async def create_subscription(
        self,
        tenant: Tenant,
        user: User,
        plan: BillingPlan,
        trial_days: int | None = None,
        metadata: dict | None = None,
    ) -> Subscription:
        """Create a new subscription via Stripe."""
        stripe_customer_id = await self.get_or_create_stripe_customer(tenant, user)

        # Create Stripe subscription
        stripe_subscription = self.stripe.subscriptions.create(
            customer=stripe_customer_id,
            items=[{"price": plan.stripe_price_id}],
            trial_period_days=trial_days or plan.trial_period_days,
            metadata={
                "tenant_id": str(tenant.id),
                "plan_id": str(plan.id),
                **(metadata or {}),
            },
            payment_behavior="default_incomplete",
            payment_settings={"save_default_payment_method": "on_subscription"},
            expand=["latest_invoice.payment_intent"],
        )

        # Create local subscription record
        subscription = Subscription(
            tenant_id=tenant.id,
            plan_id=plan.id,
            stripe_subscription_id=stripe_subscription.id,
            stripe_customer_id=stripe_customer_id,
            stripe_price_id=plan.stripe_price_id,
            status=SubscriptionStatus(stripe_subscription.status),
            current_period_start=datetime.fromtimestamp(
                stripe_subscription.current_period_start, tz=UTC
            ),
            current_period_end=datetime.fromtimestamp(
                stripe_subscription.current_period_end, tz=UTC
            ),
            trial_start=datetime.fromtimestamp(
                stripe_subscription.trial_start, tz=UTC
            ) if stripe_subscription.trial_start else None,
            trial_end=datetime.fromtimestamp(
                stripe_subscription.trial_end, tz=UTC
            ) if stripe_subscription.trial_end else None,
            cancel_at_period_end=stripe_subscription.cancel_at_period_end,
            meta_data=dict(stripe_subscription.metadata) if stripe_subscription.metadata else {},
        )

        self.session.add(subscription)
        await self.session.flush()

        # If there's a latest invoice, create it locally
        if stripe_subscription.latest_invoice:
            await self._sync_invoice_from_stripe(stripe_subscription.latest_invoice, subscription)

        return subscription

    async def cancel_subscription(
        self,
        subscription: Subscription,
        reason: str | None = None,
        cancel_at_period_end: bool = True,
    ) -> Subscription:
        """Cancel a subscription."""
        if subscription.stripe_subscription_id:
            if cancel_at_period_end:
                # Schedule cancellation at period end
                self.stripe.subscriptions.modify(
                    subscription.stripe_subscription_id,
                    cancel_at_period_end=True,
                    cancellation_details={"reason": reason} if reason else None,
                )
                subscription.cancel_at_period_end = True
                subscription.cancellation_reason = reason
            else:
                # Cancel immediately
                self.stripe.subscriptions.cancel(
                    subscription.stripe_subscription_id,
                    cancellation_details={"reason": reason} if reason else None,
                )
                subscription.status = SubscriptionStatus.canceled
                subscription.canceled_at = datetime.now(UTC)
                subscription.cancellation_reason = reason

        await self.session.flush()
        return subscription

    async def pause_subscription(
        self,
        subscription: Subscription,
        behavior: str = "void",
    ) -> Subscription:
        """Pause a subscription."""
        if subscription.stripe_subscription_id:
            self.stripe.subscriptions.modify(
                subscription.stripe_subscription_id,
                pause_collection={"behavior": behavior},
            )
            subscription.status = SubscriptionStatus.paused
            subscription.paused_at = datetime.now(UTC)
            subscription.pause_collection_behavior = behavior

        await self.session.flush()
        return subscription

    async def resume_subscription(self, subscription: Subscription) -> Subscription:
        """Resume a paused subscription."""
        if subscription.stripe_subscription_id:
            self.stripe.subscriptions.modify(
                subscription.stripe_subscription_id,
                pause_collection="",
            )
            subscription.status = SubscriptionStatus.active
            subscription.paused_at = None
            subscription.pause_collection_behavior = None

        await self.session.flush()
        return subscription

    async def update_subscription_plan(
        self,
        subscription: Subscription,
        new_plan: BillingPlan,
        proration_behavior: str = "create_prorations",
    ) -> Subscription:
        """Update subscription to a new plan."""
        if subscription.stripe_subscription_id:
            self.stripe.subscriptions.modify(
                subscription.stripe_subscription_id,
                items=[{
                    "id": subscription.stripe_subscription_id,
                    "price": new_plan.stripe_price_id,
                }],
                proration_behavior=proration_behavior,
            )
            subscription.plan_id = new_plan.id
            subscription.stripe_price_id = new_plan.stripe_price_id

        await self.session.flush()
        return subscription

    # =============================================================================
    # Invoice Management
    # =============================================================================

    async def _sync_invoice_from_stripe(
        self, stripe_invoice: StripeInvoice, subscription: Subscription
    ) -> Invoice:
        """Create or update invoice from Stripe invoice object."""
        result = await self.session.execute(
            select(Invoice).where(Invoice.stripe_invoice_id == stripe_invoice.id)
        )
        invoice = result.scalar_one_or_none()

        if not invoice:
            invoice = Invoice(
                subscription_id=subscription.id,
                tenant_id=subscription.tenant_id,
                stripe_invoice_id=stripe_invoice.id,
            )
            self.session.add(invoice)

        # Update invoice fields
        invoice.stripe_payment_intent_id = stripe_invoice.payment_intent
        invoice.number = stripe_invoice.number or f"INV-{stripe_invoice.id}"
        invoice.status = (
            InvoiceStatus(stripe_invoice.status)
            if stripe_invoice.status
            else InvoiceStatus.draft
        )
        invoice.subtotal = Decimal(stripe_invoice.subtotal or 0) / 100
        invoice.tax = Decimal(stripe_invoice.tax or 0) / 100
        invoice.total = Decimal(stripe_invoice.total or 0) / 100
        invoice.currency = Currency(stripe_invoice.currency.upper())
        invoice.period_start = datetime.fromtimestamp(
            stripe_invoice.period_start, tz=UTC
        )
        invoice.period_end = datetime.fromtimestamp(
            stripe_invoice.period_end, tz=UTC
        )
        invoice.invoice_date = datetime.fromtimestamp(
            stripe_invoice.created, tz=UTC
        )
        invoice.due_date = (
            datetime.fromtimestamp(stripe_invoice.due_date, tz=UTC)
            if stripe_invoice.due_date
            else None
        )
        invoice.paid_at = (
            datetime.fromtimestamp(
                stripe_invoice.status_transitions.paid_at, tz=UTC
            )
            if stripe_invoice.status_transitions
            and stripe_invoice.status_transitions.paid_at
            else None
        )
        invoice.voided_at = (
            datetime.fromtimestamp(
                stripe_invoice.status_transitions.voided_at, tz=UTC
            )
            if stripe_invoice.status_transitions
            and stripe_invoice.status_transitions.voided_at
            else None
        )
        invoice.hosted_invoice_url = stripe_invoice.hosted_invoice_url
        invoice.invoice_pdf = stripe_invoice.invoice_pdf
        invoice.attempt_count = stripe_invoice.attempt_count or 0
        invoice.next_payment_attempt = datetime.fromtimestamp(
            stripe_invoice.next_payment_attempt, tz=UTC
        ) if stripe_invoice.next_payment_attempt else None
        invoice.meta_data = dict(stripe_invoice.metadata) if stripe_invoice.metadata else {}

        await self.session.flush()
        return invoice

    async def create_invoice_manually(
        self,
        subscription: Subscription,
        period_start: datetime,
        period_end: datetime,
        description: str | None = None,
    ) -> Invoice:
        """Create an invoice manually (for metered billing)."""
        invoice = Invoice(
            subscription_id=subscription.id,
            tenant_id=subscription.tenant_id,
            number=f"INV-{subscription.id}-{period_start.strftime('%Y%m%d')}",
            status=InvoiceStatus.draft,
            period_start=period_start,
            period_end=period_end,
            invoice_date=datetime.now(UTC),
            currency=Currency.usd,
        )
        self.session.add(invoice)
        await self.session.flush()
        return invoice

    # =============================================================================
    # Payment Management
    # =============================================================================

    async def _sync_payment_from_stripe(
        self, stripe_payment_intent: StripePaymentIntent, invoice: Invoice
    ) -> Payment:
        """Create or update payment from Stripe payment intent."""
        result = await self.session.execute(
            select(Payment).where(Payment.stripe_payment_intent_id == stripe_payment_intent.id)
        )
        payment = result.scalar_one_or_none()

        if not payment:
            payment = Payment(
                invoice_id=invoice.id,
                tenant_id=invoice.tenant_id,
                stripe_payment_intent_id=stripe_payment_intent.id,
            )
            self.session.add(payment)

        payment.stripe_charge_id = stripe_payment_intent.latest_charge
        payment.amount = Decimal(stripe_payment_intent.amount or 0) / 100
        payment.currency = Currency(stripe_payment_intent.currency.upper())
        payment.status = PaymentStatus(stripe_payment_intent.status)
        payment.payment_method_type = (
            stripe_payment_intent.payment_method_types[0]
            if stripe_payment_intent.payment_method_types
            else None
        )
        payment.payment_method_details = (
            stripe_payment_intent.payment_method_details or {}
        )
        payment.receipt_url = (
            stripe_payment_intent.charges.data[0].receipt_url
            if stripe_payment_intent.charges.data
            else None
        )
        payment.processed_at = datetime.fromtimestamp(
            stripe_payment_intent.created, tz=UTC
        )
        payment.failure_code = (
            stripe_payment_intent.last_payment_error.code
            if stripe_payment_intent.last_payment_error
            else None
        )
        payment.failure_message = (
            stripe_payment_intent.last_payment_error.message
            if stripe_payment_intent.last_payment_error
            else None
        )

        await self.session.flush()
        return payment

    # =============================================================================
    # Usage Metering
    # =============================================================================

    async def record_usage(
        self,
        subscription: Subscription,
        metric_name: str,
        quantity: int,
        timestamp: datetime | None = None,
        reference_id: str | None = None,
        reference_type: str | None = None,
    ) -> UsageRecord:
        """Record usage for metered billing."""
        timestamp = timestamp or datetime.now(UTC)

        # Determine billing period
        period_start = (
            subscription.current_period_start
            or timestamp.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        )
        # Calculate period end based on interval
        if subscription.plan and subscription.plan.interval == BillingInterval.month:
            if period_start.month == 12:
                period_end = period_start.replace(year=period_start.year + 1, month=1)
            else:
                period_end = period_start.replace(month=period_start.month + 1)
        else:
            period_end = period_start.replace(year=period_start.year + 1)

        usage = UsageRecord(
            subscription_id=subscription.id,
            tenant_id=subscription.tenant_id,
            metric_name=metric_name,
            quantity=quantity,
            timestamp=timestamp,
            period_start=period_start,
            period_end=period_end,
            reference_id=reference_id,
            reference_type=reference_type,
        )

        self.session.add(usage)
        await self.session.flush()

        # Report to Stripe if subscription has stripe item
        if subscription.stripe_subscription_id and subscription.plan:
            # Find the subscription item for this metric
            stripe_sub = self.stripe.subscriptions.retrieve(subscription.stripe_subscription_id)
            for item in stripe_sub.items.data:
                if item.price.metadata.get("metric_name") == metric_name:
                    self.stripe.subscription_items.create_usage_record(
                        item.id,
                        quantity=quantity,
                        timestamp=int(timestamp.timestamp()),
                        action="increment",
                    )
                    break

        return usage

    async def get_usage_summary(
        self,
        subscription: Subscription,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, int]:
        """Get usage summary for a subscription period."""
        result = await self.session.execute(
            select(
                UsageRecord.metric_name,
                func.sum(UsageRecord.quantity).label("total")
            ).where(
                and_(
                    UsageRecord.subscription_id == subscription.id,
                    UsageRecord.timestamp >= period_start,
                    UsageRecord.timestamp <= period_end,
                )
            ).group_by(UsageRecord.metric_name)
        )
        return {row.metric_name: row.total for row in result.all()}

    # =============================================================================
    # Tax Calculation
    # =============================================================================

    async def calculate_tax(
        self,
        subtotal: Decimal,
        tenant: Tenant,
        tax_rate: Decimal | None = None,
        tax_type: str | None = None,
        is_interstate: bool = False,
    ) -> dict:
        """Calculate tax for an invoice subtotal based on tenant location."""
        if tenant.country == "IN":
            # Indian GST calculation
            breakdown = tax_service.calculate_gst_india(
                subtotal=subtotal,
                tenant=tenant,
                gst_rate=tax_rate or Decimal("0.18"),
                is_interstate=is_interstate,
            )
        elif tenant.country in ("GB", "DE", "FR", "AE", "ZA") or (
            tenant.country and tenant.country in DEFAULT_TAX_RATES
        ):
            # EU/UK VAT calculation
            breakdown = tax_service.calculate_vat_eu(
                subtotal=subtotal,
                tenant=tenant,
                vat_rate=tax_rate,
            )
        else:
            # Generic tax calculation
            breakdown = tax_service.calculate_tax(
                subtotal=subtotal,
                tenant=tenant,
                tax_rate=tax_rate,
                tax_type=tax_type,
            )

        return {
            "subtotal": str(breakdown.subtotal),
            "tax_amount": str(breakdown.tax_amount),
            "total": str(breakdown.total),
            "tax_rate": str(breakdown.rates[0].rate) if breakdown.rates else "0",
            "tax_type": breakdown.rates[0].tax_type if breakdown.rates else "none",
            "tax_country": breakdown.rates[0].country if breakdown.rates else "US",
            "tax_region": breakdown.rates[0].region,
            "tax_number": breakdown.tax_number,
            "breakdown": {
                "subtotal": str(breakdown.subtotal),
                "tax_amount": str(breakdown.tax_amount),
                "total": str(breakdown.total),
                "rates": [
                    {
                        "rate": str(r.rate),
                        "type": r.tax_type,
                        "country": r.country,
                        "region": r.region,
                        "description": r.description,
                    }
                    for r in breakdown.rates
                ],
                "tax_number": breakdown.tax_number,
            },
        }

    async def apply_tax_to_invoice(self, invoice: Invoice, tenant: Tenant) -> Invoice:
        """Apply tax calculation to an invoice."""
        tax_result = await self.calculate_tax(
            subtotal=invoice.subtotal,
            tenant=tenant,
        )

        invoice.tax = Decimal(tax_result["tax_amount"])
        invoice.total = Decimal(tax_result["total"])
        invoice.tax_rate = Decimal(tax_result["tax_rate"])
        invoice.tax_type = tax_result["tax_type"]
        invoice.tax_country = tax_result["tax_country"]
        invoice.tax_region = tax_result["tax_region"]
        invoice.tax_number = tax_result["tax_number"]
        invoice.tax_breakdown = tax_result["breakdown"]

        await self.session.flush()
        return invoice

    # =============================================================================
    # Currency Conversion
    # =============================================================================

    async def convert_currency(
        self,
        amount: Decimal,
        from_currency: Currency,
        to_currency: Currency,
        date: datetime | None = None,
    ) -> dict:
        """Convert amount from one currency to another."""
        currency_service = CurrencyService(self.session)
        result = await currency_service.convert(amount, from_currency, to_currency, date)

        return {
            "from_amount": str(result.from_amount),
            "from_currency": result.from_currency.value,
            "to_amount": str(result.to_amount),
            "to_currency": result.to_currency.value,
            "rate": str(result.rate),
            "rate_date": result.rate_date.isoformat(),
            "rate_source": result.rate_source,
        }

    async def convert_invoice_amounts(
        self,
        invoice: Invoice,
        target_currency: Currency,
        date: datetime | None = None,
    ) -> dict:
        """Convert all invoice amounts to target currency."""
        currency_service = CurrencyService(self.session)
        return await currency_service.convert_invoice_amounts(invoice, target_currency, date)

    async def set_exchange_rate(
        self,
        base_currency: Currency,
        target_currency: Currency,
        rate: Decimal,
        date: datetime | None = None,
        source: str = "manual",
    ) -> dict:
        """Set or update an exchange rate."""
        currency_service = CurrencyService(self.session)
        exchange_rate = await currency_service.set_exchange_rate(
            base_currency, target_currency, rate, date, source
        )

        return {
            "id": exchange_rate.id,
            "base_currency": exchange_rate.base_currency.value,
            "target_currency": exchange_rate.target_currency.value,
            "rate": str(exchange_rate.rate),
            "source": exchange_rate.source,
            "date": exchange_rate.date.isoformat(),
            "is_active": exchange_rate.is_active,
        }

    async def get_latest_exchange_rates(
        self,
        base_currency: Currency = Currency.usd,
        limit: int = 50,
    ) -> list[dict]:
        """Get latest exchange rates for a base currency."""
        currency_service = CurrencyService(self.session)
        rates = await currency_service.get_latest_rates(base_currency, limit)

        return [
            {
                "id": r.id,
                "base_currency": r.base_currency.value,
                "target_currency": r.target_currency.value,
                "rate": str(r.rate),
                "source": r.source,
                "date": r.date.isoformat(),
                "is_active": r.is_active,
            }
            for r in rates
        ]

    # =============================================================================
    # Email Integration
    # =============================================================================

    def _get_email_service(self) -> EmailService:
        """Get email service instance with DB config."""
        return EmailService(db=self.session)

    def _get_billing_url(self, tenant: Tenant) -> str:
        """Get billing dashboard URL for tenant."""
        # In production, this would come from tenant settings or config
        return (
            f"https://app.luck.example.com/billing?tenant={tenant.id}"
        )

    async def _send_invoice_created_email(
        self, invoice: Invoice, subscription: Subscription
    ) -> None:
        """Send invoice created email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == invoice.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            # Format amounts
            formatted_total = f"{invoice.currency.value.upper()} {invoice.total:,.2f}"
            period_start = invoice.period_start.strftime("%B %d, %Y")
            period_end = invoice.period_end.strftime("%B %d, %Y")
            due_date = invoice.due_date.strftime("%B %d, %Y") if invoice.due_date else "N/A"

            await email_service.send_invoice_created(
                to=user.email,
                name=user.name or "Customer",
                invoice_number=invoice.number,
                formatted_total=formatted_total,
                period_start=period_start,
                period_end=period_end,
                due_date=due_date,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send invoice created email: {e}")

    async def _send_payment_failed_email(
        self, invoice: Invoice, failure_reason: str, next_retry_date: str
    ) -> None:
        """Send payment failed email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == invoice.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            formatted_total = f"{invoice.currency.value.upper()} {invoice.total:,.2f}"

            await email_service.send_payment_failed(
                to=user.email,
                name=user.name or "Customer",
                invoice_number=invoice.number,
                formatted_total=formatted_total,
                failure_reason=failure_reason,
                next_retry_date=next_retry_date,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send payment failed email: {e}")

    async def _send_payment_succeeded_email(self, invoice: Invoice, payment: Payment) -> None:
        """Send payment succeeded email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == invoice.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            formatted_total = f"{invoice.currency.value.upper()} {invoice.total:,.2f}"
            payment_method = payment.payment_method_type or "Card"
            payment_date = (
                payment.processed_at.strftime("%B %d, %Y")
                if payment.processed_at
                else "Today"
            )

            await email_service.send_payment_succeeded(
                to=user.email,
                name=user.name or "Customer",
                invoice_number=invoice.number,
                formatted_total=formatted_total,
                payment_method=payment_method,
                payment_date=payment_date,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send payment succeeded email: {e}")

    async def _send_subscription_created_email(
        self, subscription: Subscription, plan: BillingPlan
    ) -> None:
        """Send subscription created email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == subscription.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            billing_interval = f"{plan.interval.value}"
            if plan.interval_count > 1:
                billing_interval = f"Every {plan.interval_count} {plan.interval.value}(s)"

            formatted_amount = f"{plan.currency.value.upper()} {plan.amount:,.2f}"
            next_billing_date = (
                subscription.current_period_end.strftime("%B %d, %Y")
                if subscription.current_period_end
                else "N/A"
            )

            await email_service.send_subscription_created(
                to=user.email,
                name=user.name or "Customer",
                plan_name=plan.name,
                billing_interval=billing_interval,
                formatted_amount=formatted_amount,
                next_billing_date=next_billing_date,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send subscription created email: {e}")

    async def _send_subscription_canceled_email(
        self, subscription: Subscription, plan: BillingPlan
    ) -> None:
        """Send subscription canceled email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == subscription.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            canceled_date = (
                subscription.canceled_at.strftime("%B %d, %Y")
                if subscription.canceled_at
                else "Today"
            )
            access_until = (
                subscription.current_period_end.strftime("%B %d, %Y")
                if subscription.current_period_end
                else "N/A"
            )

            await email_service.send_subscription_canceled(
                to=user.email,
                name=user.name or "Customer",
                plan_name=plan.name,
                canceled_date=canceled_date,
                access_until=access_until,
                cancellation_reason=subscription.cancellation_reason,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send subscription canceled email: {e}")

    async def _send_subscription_renewed_email(
        self, subscription: Subscription, plan: BillingPlan
    ) -> None:
        """Send subscription renewed email."""
        try:
            result = await self.session.execute(
                select(Tenant).where(Tenant.id == subscription.tenant_id)
            )
            tenant = result.scalar_one_or_none()
            if not tenant:
                return

            result = await self.session.execute(
                select(User).where(User.tenant_id == tenant.id).limit(1)
            )
            user = result.scalar_one_or_none()
            if not user:
                return

            email_service = self._get_email_service()
            billing_url = self._get_billing_url(tenant)

            billing_interval = f"{plan.interval.value}"
            if plan.interval_count > 1:
                billing_interval = f"Every {plan.interval_count} {plan.interval.value}(s)"

            formatted_amount = f"{plan.currency.value.upper()} {plan.amount:,.2f}"
            period_start = (
                subscription.current_period_start.strftime("%B %d, %Y")
                if subscription.current_period_start
                else "N/A"
            )
            period_end = (
                subscription.current_period_end.strftime("%B %d, %Y")
                if subscription.current_period_end
                else "N/A"
            )
            next_renewal_date = (
                subscription.current_period_end.strftime("%B %d, %Y")
                if subscription.current_period_end
                else "N/A"
            )

            await email_service.send_subscription_renewed(
                to=user.email,
                name=user.name or "Customer",
                plan_name=plan.name,
                billing_interval=billing_interval,
                formatted_amount=formatted_amount,
                period_start=period_start,
                period_end=period_end,
                next_renewal_date=next_renewal_date,
                billing_url=billing_url,
            )
        except Exception as e:
            logger.warning(f"Failed to send subscription renewed email: {e}")

    # =============================================================================
    # Checkout & Portal
    # =============================================================================

    async def create_checkout_session(
        self,
        tenant: Tenant,
        user: User,
        plan: BillingPlan,
        success_url: str,
        cancel_url: str,
        metadata: dict | None = None,
    ) -> StripeCheckoutSession:
        """Create a Stripe checkout session for subscription."""
        stripe_customer_id = await self.get_or_create_stripe_customer(tenant, user)

        session = self.stripe.checkout.sessions.create(
            customer=stripe_customer_id,
            mode="subscription",
            line_items=[{
                "price": plan.stripe_price_id,
                "quantity": 1,
            }],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={
                "tenant_id": str(tenant.id),
                "plan_id": str(plan.id),
                **(metadata or {}),
            },
            subscription_data={
                "metadata": {
                    "tenant_id": str(tenant.id),
                    "plan_id": str(plan.id),
                }
            },
            allow_promotion_codes=True,
            billing_address_collection="required",
        )

        return session

    async def create_billing_portal_session(
        self,
        tenant: Tenant,
        return_url: str,
    ) -> StripePortalSession:
        """Create a Stripe billing portal session."""
        result = await self.session.execute(
            select(Subscription).where(Subscription.tenant_id == tenant.id)
        )
        subscription = result.scalar_one_or_none()

        if not subscription or not subscription.stripe_customer_id:
            raise ValueError("No Stripe customer found for tenant")

        session = self.stripe.billing_portal.sessions.create(
            customer=subscription.stripe_customer_id,
            return_url=return_url,
        )

        return session

    # =============================================================================
    # Webhook Handling
    # =============================================================================

    async def log_webhook_event(
        self,
        event: StripeEvent,
        request_ip: str | None = None,
        request_signature: str | None = None,
    ) -> WebhookEvent:
        """Log a webhook event for audit and replay."""
        webhook_event = WebhookEvent(
            stripe_event_id=event.id,
            event_type=event.type,
            api_version=event.api_version,
            payload=json.dumps(event.to_dict()),
            request_ip=request_ip,
            request_signature=request_signature,
        )
        self.session.add(webhook_event)
        await self.session.flush()
        return webhook_event

    async def process_webhook_event(self, webhook_event: WebhookEvent) -> bool:
        """Process a webhook event based on its type."""
        try:
            event_data = json.loads(webhook_event.payload)
            event_type = webhook_event.event_type

            # Dispatch to appropriate handler
            if event_type == "customer.subscription.created":
                await self._handle_subscription_created(event_data)
            elif event_type == "customer.subscription.updated":
                await self._handle_subscription_updated(event_data)
            elif event_type == "customer.subscription.deleted":
                await self._handle_subscription_deleted(event_data)
            elif event_type == "invoice.created":
                await self._handle_invoice_created(event_data)
            elif event_type == "invoice.finalized":
                await self._handle_invoice_finalized(event_data)
            elif event_type == "invoice.paid":
                await self._handle_invoice_paid(event_data)
            elif event_type == "invoice.payment_failed":
                await self._handle_invoice_payment_failed(event_data)
            elif event_type == "payment_intent.succeeded":
                await self._handle_payment_intent_succeeded(event_data)
            elif event_type == "payment_intent.payment_failed":
                await self._handle_payment_intent_failed(event_data)
            elif event_type == "charge.refunded":
                await self._handle_charge_refunded(event_data)
            elif event_type == "charge.dispute.created":
                await self._handle_dispute_created(event_data)
            elif event_type == "charge.dispute.updated":
                await self._handle_dispute_updated(event_data)
            elif event_type == "charge.dispute.closed":
                await self._handle_dispute_closed(event_data)
            else:
                logger.info(f"Unhandled webhook event type: {event_type}")

            webhook_event.processed = True
            webhook_event.processed_at = datetime.now(UTC)
            await self.session.flush()
            return True

        except Exception as e:
            logger.error(f"Failed to process webhook {webhook_event.stripe_event_id}: {e}")
            webhook_event.processing_error = str(e)
            webhook_event.retry_count += 1
            await self.session.flush()
            return False

    async def _handle_subscription_created(self, event_data: dict) -> None:
        """Handle subscription created webhook."""
        sub_data = event_data["data"]["object"]
        await self._sync_subscription_from_stripe(sub_data)
        # Send subscription created email
        result = await self.session.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == sub_data["id"])
        )
        subscription = result.scalar_one_or_none()
        if subscription:
            result = await self.session.execute(
                select(BillingPlan).where(BillingPlan.id == subscription.plan_id)
            )
            plan = result.scalar_one_or_none()
            if plan:
                await self._send_subscription_created_email(subscription, plan)

    async def _handle_subscription_updated(self, event_data: dict) -> None:
        """Handle subscription updated webhook."""
        sub_data = event_data["data"]["object"]
        stripe_sub_id = sub_data["id"]

        result = await self.session.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
        )
        subscription = result.scalar_one_or_none()

        # Check if subscription was canceled
        was_canceled = False
        is_canceled = (
            subscription
            and subscription.status != SubscriptionStatus.canceled
            and sub_data.get("status") == "canceled"
        )
        if is_canceled:
            was_canceled = True

        await self._sync_subscription_from_stripe(sub_data)

        # Send subscription canceled email if status changed to canceled
        if was_canceled:
            result = await self.session.execute(
                select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
            )
            subscription = result.scalar_one_or_none()
            if subscription:
                result = await self.session.execute(
                    select(BillingPlan).where(BillingPlan.id == subscription.plan_id)
                )
                plan = result.scalar_one_or_none()
                if plan:
                    await self._send_subscription_canceled_email(subscription, plan)

    async def _handle_subscription_deleted(self, event_data: dict) -> None:
        """Handle subscription deleted webhook."""
        sub_data = event_data["data"]["object"]
        stripe_sub_id = sub_data["id"]

        result = await self.session.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
        )
        subscription = result.scalar_one_or_none()

        if subscription:
            subscription.status = SubscriptionStatus.canceled
            subscription.canceled_at = datetime.now(UTC)
            await self.session.flush()

            # Send subscription canceled email
            result = await self.session.execute(
                select(BillingPlan).where(BillingPlan.id == subscription.plan_id)
            )
            plan = result.scalar_one_or_none()
            if plan:
                await self._send_subscription_canceled_email(subscription, plan)

    async def _sync_subscription_from_stripe(self, stripe_sub: dict) -> None:
        """Sync subscription from Stripe data."""
        stripe_sub_id = stripe_sub["id"]
        metadata = stripe_sub.get("metadata", {})
        tenant_id = metadata.get("tenant_id")

        if not tenant_id:
            logger.warning(f"Subscription {stripe_sub_id} missing tenant_id in metadata")
            return

        result = await self.session.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
        )
        subscription = result.scalar_one_or_none()

        if not subscription:
            # Try to find by tenant
            result = await self.session.execute(
                select(Subscription).where(Subscription.tenant_id == int(tenant_id))
            )
            subscription = result.scalar_one_or_none()

        if subscription:
            subscription.stripe_subscription_id = stripe_sub_id
            subscription.status = SubscriptionStatus(stripe_sub["status"])
            subscription.current_period_start = datetime.fromtimestamp(
                stripe_sub["current_period_start"], tz=UTC
            )
            subscription.current_period_end = datetime.fromtimestamp(
                stripe_sub["current_period_end"], tz=UTC
            )
            subscription.cancel_at_period_end = stripe_sub.get("cancel_at_period_end", False)
            subscription.canceled_at = datetime.fromtimestamp(
                stripe_sub["canceled_at"], tz=UTC
            ) if stripe_sub.get("canceled_at") else None
            subscription.meta_data = dict(stripe_sub.get("metadata", {}))
            await self.session.flush()

    async def _handle_invoice_created(self, event_data: dict) -> None:
        """Handle invoice created webhook."""
        inv_data = event_data["data"]["object"]
        await self._sync_invoice_from_stripe_data(inv_data)

    async def _handle_invoice_finalized(self, event_data: dict) -> None:
        """Handle invoice finalized webhook."""
        inv_data = event_data["data"]["object"]
        invoice = await self._sync_invoice_from_stripe_data(inv_data)
        if invoice:
            # Send invoice created email
            result = await self.session.execute(
                select(Subscription).where(Subscription.id == invoice.subscription_id)
            )
            subscription = result.scalar_one_or_none()
            if subscription:
                result = await self.session.execute(
                    select(BillingPlan).where(BillingPlan.id == subscription.plan_id)
                )
                plan = result.scalar_one_or_none()
                if plan:
                    await self._send_invoice_created_email(invoice, subscription)

    async def _handle_invoice_paid(self, event_data: dict) -> None:
        """Handle invoice paid webhook."""
        inv_data = event_data["data"]["object"]
        invoice = await self._sync_invoice_from_stripe_data(inv_data)
        if invoice:
            # Resolve any active dunning process
            dunning_service = DunningService(self.session)
            await dunning_service.resolve_dunning(invoice)

            # Send payment succeeded email
            result = await self.session.execute(
                select(Payment).where(
                    Payment.invoice_id == invoice.id,
                    Payment.status == PaymentStatus.succeeded,
                )
            )
            payment = result.scalar_one_or_none()
            if payment:
                await self._send_payment_succeeded_email(invoice, payment)

    async def _handle_invoice_payment_failed(self, event_data: dict) -> None:
        """Handle invoice payment failed webhook."""
        inv_data = event_data["data"]["object"]
        invoice = await self._sync_invoice_from_stripe_data(inv_data)
        if invoice and invoice.status == InvoiceStatus.open:
            # Start dunning process for failed payment
            dunning_service = DunningService(self.session)
            await dunning_service.start_dunning(invoice)

            # Send payment failed email
            failure_reason = inv_data.get("last_payment_error", {}).get(
                "message", "Payment failed"
            )
            next_retry = inv_data.get("next_payment_attempt")
            next_retry_date = (
                datetime.fromtimestamp(next_retry, tz=UTC).strftime("%B %d, %Y")
                if next_retry
                else "Soon"
            )
            await self._send_payment_failed_email(invoice, failure_reason, next_retry_date)

    async def _sync_invoice_from_stripe_data(self, stripe_inv: dict) -> Invoice | None:
        """Sync invoice from Stripe data."""
        _stripe_inv_id = stripe_inv["id"]
        subscription_id = stripe_inv.get("subscription")

        if not subscription_id:
            return None

        # Find local subscription
        result = await self.session.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == subscription_id)
        )
        subscription = result.scalar_one_or_none()

        if not subscription:
            logger.warning(f"No local subscription found for Stripe subscription {subscription_id}")
            return None

        return await self._sync_invoice_from_stripe(
            StripeInvoice.construct_from(stripe_inv, StripeSubscription),
            subscription
        )

    async def _handle_payment_intent_succeeded(self, event_data: dict) -> None:
        """Handle payment intent succeeded webhook."""
        pi_data = event_data["data"]["object"]
        invoice_id = pi_data.get("invoice")

        if invoice_id:
            result = await self.session.execute(
                select(Invoice).where(Invoice.stripe_invoice_id == invoice_id)
            )
            invoice = result.scalar_one_or_none()

            if invoice:
                await self._sync_payment_from_stripe(
                    StripePaymentIntent.construct_from(pi_data, StripePaymentIntent),
                    invoice
                )

    async def _handle_payment_intent_failed(self, event_data: dict) -> None:
        """Handle payment intent failed webhook."""
        pi_data = event_data["data"]["object"]
        invoice_id = pi_data.get("invoice")

        if invoice_id:
            result = await self.session.execute(
                select(Invoice).where(Invoice.stripe_invoice_id == invoice_id)
            )
            invoice = result.scalar_one_or_none()

            if invoice:
                await self._sync_payment_from_stripe(
                    StripePaymentIntent.construct_from(pi_data, StripePaymentIntent),
                    invoice
                )

    async def _handle_charge_refunded(self, event_data: dict) -> None:
        """Handle charge refunded webhook."""
        charge_data = event_data["data"]["object"]
        payment_intent_id = charge_data.get("payment_intent")

        if payment_intent_id:
            result = await self.session.execute(
                select(Payment).where(Payment.stripe_payment_intent_id == payment_intent_id)
            )
            payment = result.scalar_one_or_none()

            if payment:
                payment.refunded_at = datetime.now(UTC)
                payment.refund_amount = Decimal(charge_data.get("amount_refunded", 0)) / 100
                payment.refund_reason = charge_data.get("refund_reason")
                refunds_data = charge_data.get("refunds", {}).get("data", [])
                payment.stripe_refund_id = refunds_data[0].get("id") if refunds_data else None
                await self.session.flush()

    async def _handle_dispute_created(self, event_data: dict) -> None:
        """Handle dispute created webhook."""
        dispute_data = event_data["data"]["object"]
        _charge_id = dispute_data.get("charge")
        payment_intent_id = dispute_data.get("payment_intent")

        if payment_intent_id:
            result = await self.session.execute(
                select(Payment).where(Payment.stripe_payment_intent_id == payment_intent_id)
            )
            payment = result.scalar_one_or_none()

            if payment:
                payment.dispute_id = dispute_data.get("id")
                payment.dispute_status = dispute_data.get("status")
                payment.dispute_reason = dispute_data.get("reason")
                payment.dispute_amount = Decimal(dispute_data.get("amount", 0)) / 100
                payment.dispute_currency = Currency(
                    dispute_data.get("currency", "usd").upper()
                )
                payment.dispute_initiated_at = datetime.fromtimestamp(
                    dispute_data.get("created", 0), tz=UTC
                )
                evidence_due_by = (
                    dispute_data.get("evidence_details", {}).get("due_by")
                )
                payment.dispute_evidence_due_by = (
                    datetime.fromtimestamp(evidence_due_by, tz=UTC)
                    if evidence_due_by
                    else None
                )
                payment.dispute_evidence_submitted = dispute_data.get(
                    "evidence_details", {}
                ).get("has_evidence", False)
                await self.session.flush()

    async def _handle_dispute_updated(self, event_data: dict) -> None:
        """Handle dispute updated webhook."""
        dispute_data = event_data["data"]["object"]
        payment_intent_id = dispute_data.get("payment_intent")

        if payment_intent_id:
            result = await self.session.execute(
                select(Payment).where(Payment.stripe_payment_intent_id == payment_intent_id)
            )
            payment = result.scalar_one_or_none()

            if payment:
                payment.dispute_status = dispute_data.get("status")
                evidence_details = dispute_data.get("evidence_details", {})
                payment.dispute_evidence_submitted = evidence_details.get(
                    "has_evidence", False
                )
                evidence_due_by = evidence_details.get("due_by")
                payment.dispute_evidence_due_by = (
                    datetime.fromtimestamp(evidence_due_by, tz=UTC)
                    if evidence_due_by
                    else None
                )
                await self.session.flush()

    async def _handle_dispute_closed(self, event_data: dict) -> None:
        """Handle dispute closed webhook."""
        dispute_data = event_data["data"]["object"]
        payment_intent_id = dispute_data.get("payment_intent")

        if payment_intent_id:
            result = await self.session.execute(
                select(Payment).where(Payment.stripe_payment_intent_id == payment_intent_id)
            )
            payment = result.scalar_one_or_none()

            if payment:
                payment.dispute_status = dispute_data.get("status")
                payment.dispute_closed_at = datetime.now(UTC)
                await self.session.flush()
