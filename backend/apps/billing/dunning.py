"""Dunning management for failed payments and grace periods."""

from datetime import UTC, datetime, timedelta
from enum import Enum as PyEnum
import logging

from apps.billing.models import Invoice, InvoiceStatus, Subscription, SubscriptionStatus
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class DunningStage(PyEnum):
    """Dunning stages for failed payments."""
    NONE = 0           # Not in dunning
    STAGE_1 = 1        # First retry (immediate)
    STAGE_2 = 2        # Second retry (3 days)
    STAGE_3 = 3        # Third retry (7 days)
    FINAL = 4          # Final attempt / suspension


# Dunning configuration
DUNNING_CONFIG = {
    DunningStage.STAGE_1: {
        "delay_days": 0,      # Immediate retry
        "notify": True,
    },
    DunningStage.STAGE_2: {
        "delay_days": 3,      # 3 days after first failure
        "notify": True,
    },
    DunningStage.STAGE_3: {
        "delay_days": 7,      # 7 days after second failure
        "notify": True,
    },
    DunningStage.FINAL: {
        "delay_days": 14,     # 14 days after third failure - final attempt
        "notify": True,
        "suspend": True,      # Suspend subscription if this fails
    },
}

DEFAULT_GRACE_PERIOD_DAYS = 14


class DunningService:
    """Manage dunning process for failed invoice payments."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def start_dunning(self, invoice: Invoice) -> Invoice:
        """
        Start the dunning process for a failed invoice.

        This is called when an invoice payment fails.
        """
        if invoice.dunning_stage != DunningStage.NONE:
            # Already in dunning, don't restart
            return invoice

        invoice.dunning_stage = DunningStage.STAGE_1
        invoice.dunning_started_at = datetime.now(UTC)
        invoice.grace_period_ends_at = datetime.now(UTC) + timedelta(days=DEFAULT_GRACE_PERIOD_DAYS)

        # Schedule first retry
        invoice.next_payment_attempt = self._calculate_next_attempt(DunningStage.STAGE_1)
        invoice.attempt_count = 1

        await self.session.flush()

        # Send dunning notification email (best effort, non-blocking)
        await self._send_dunning_notification(invoice, DunningStage.STAGE_1)

        return invoice

    async def advance_dunning(self, invoice: Invoice) -> Invoice:
        """
        Advance invoice to next dunning stage.

        Called by a scheduled job that checks for overdue payment attempts.
        """
        if invoice.dunning_stage == DunningStage.NONE:
            return await self.start_dunning(invoice)

        if invoice.dunning_stage >= DunningStage.FINAL:
            # Already at final stage, suspend subscription
            return await self._suspend_subscription(invoice)

        # Move to next stage
        next_stage = DunningStage(invoice.dunning_stage + 1)
        invoice.dunning_stage = next_stage

        # Schedule next retry
        invoice.next_payment_attempt = self._calculate_next_attempt(next_stage)
        invoice.attempt_count += 1

        await self.session.flush()

        # Send dunning notification email (best effort, non-blocking)
        await self._send_dunning_notification(invoice, next_stage)

        if next_stage == DunningStage.FINAL:
            # On final stage, also suspend if payment fails
            pass  # Will be handled when final attempt fails

        return invoice

    async def resolve_dunning(self, invoice: Invoice) -> Invoice:
        """
        Resolve dunning when payment succeeds.

        Clears dunning state and updates invoice.
        """
        invoice.dunning_stage = DunningStage.NONE
        invoice.dunning_started_at = None
        invoice.grace_period_ends_at = None
        invoice.next_payment_attempt = None
        invoice.status = InvoiceStatus.paid
        invoice.paid_at = datetime.now(UTC)

        await self.session.flush()

        # Send payment success notification (best effort)
        try:
            from apps.email.service import EmailService

            email_svc = EmailService(db=self.db)
            # Look up subscription owner's email
            result = await self.db.execute(
                select(Subscription).where(Subscription.id == invoice.subscription_id)
            )
            subscription = result.scalar_one_or_none()
            if subscription and subscription.user_id:
                from apps.auth.models import User

                user_result = await self.db.execute(
                    select(User).where(User.id == subscription.user_id)
                )
                user = user_result.scalar_one_or_none()
                if user and user.email:
                    plan_name = subscription.plan_name or "your plan"
                    await email_svc.send_subscription_confirmation(
                        to=user.email,
                        name=user.name or "User",
                        plan_name=plan_name,
                    )
        except Exception:
            pass  # Non-blocking — dunning resolved is the important part

        return invoice

    async def void_invoice(self, invoice: Invoice, reason: str = "Dunning exhausted") -> Invoice:
        """Void an invoice after dunning is exhausted."""
        invoice.status = InvoiceStatus.void
        invoice.voided_at = datetime.now(UTC)
        invoice.meta_data = {**(invoice.meta_data or {}), "void_reason": reason}

        await self.session.flush()

        # Suspend subscription if not already suspended
        result = await self.session.execute(
            select(Subscription).where(Subscription.id == invoice.subscription_id)
        )
        subscription = result.scalar_one_or_none()
        if subscription and subscription.status not in (
            SubscriptionStatus.canceled,
            SubscriptionStatus.paused,
        ):
            subscription.status = SubscriptionStatus.canceled
            subscription.canceled_at = datetime.now(UTC)
            subscription.cancellation_reason = f"Payment failed after dunning: {reason}"
            await self.session.flush()

        return invoice

    def _calculate_next_attempt(self, stage: DunningStage) -> datetime:
        """Calculate next payment attempt time for a dunning stage."""
        config = DUNNING_CONFIG.get(stage, {})
        delay_days = config.get("delay_days", 0)
        return datetime.now(UTC) + timedelta(days=delay_days)

    async def _suspend_subscription(self, invoice: Invoice) -> Invoice:
        """Suspend subscription after final dunning failure."""
        result = await self.session.execute(
            select(Subscription).where(Subscription.id == invoice.subscription_id)
        )
        subscription = result.scalar_one_or_none()

        if subscription:
            subscription.status = SubscriptionStatus.past_due
            subscription.canceled_at = datetime.now(UTC)
            subscription.cancellation_reason = "Payment failed after all dunning attempts"
            await self.session.flush()

        return invoice

    async def get_invoices_in_dunning(self) -> list[Invoice]:
        """Get all invoices currently in dunning that need retry."""
        now = datetime.now(UTC)
        result = await self.session.execute(
            select(Invoice).where(
                and_(
                    Invoice.dunning_stage > DunningStage.NONE,
                    Invoice.dunning_stage < DunningStage.FINAL,
                    Invoice.next_payment_attempt <= now,
                    Invoice.status == InvoiceStatus.open,
                )
            )
        )
        return result.scalars().all()

    async def get_overdue_invoices(self, days_overdue: int = 1) -> list[Invoice]:
        """Get invoices that are overdue and not in dunning."""
        cutoff = datetime.now(UTC) - timedelta(days=days_overdue)
        result = await self.session.execute(
            select(Invoice).where(
                and_(
                    Invoice.due_date <= cutoff,
                    Invoice.status == InvoiceStatus.open,
                    Invoice.dunning_stage == DunningStage.NONE,
                )
            )
        )
        return result.scalars().all()

    async def process_dunning_cycle(self) -> dict:
        """
        Run a full dunning cycle.

        This should be called by a scheduled job (e.g., daily via cron).
        """
        results = {
            "started_dunning": 0,
            "advanced_dunning": 0,
            "voided_invoices": 0,
            "errors": [],
        }

        # Start dunning for newly overdue invoices
        overdue = await self.get_overdue_invoices()
        for invoice in overdue:
            try:
                await self.start_dunning(invoice)
                results["started_dunning"] += 1
            except Exception as e:
                results["errors"].append(f"Invoice {invoice.id}: {e!s}")

        # Advance dunning for invoices due for retry
        in_dunning = await self.get_invoices_in_dunning()
        for invoice in in_dunning:
            try:
                await self.advance_dunning(invoice)
                results["advanced_dunning"] += 1
            except Exception as e:
                results["errors"].append(f"Invoice {invoice.id}: {e!s}")

        # Check for final stage invoices that have passed their grace period
        now = datetime.now(UTC)
        result = await self.session.execute(
            select(Invoice).where(
                and_(
                    Invoice.dunning_stage == DunningStage.FINAL,
                    Invoice.grace_period_ends_at <= now,
                    Invoice.status == InvoiceStatus.open,
                )
            )
        )
        final_invoices = result.scalars().all()

        for invoice in final_invoices:
            try:
                await self.void_invoice(invoice)
                results["voided_invoices"] += 1
            except Exception as e:
                results["errors"].append(f"Invoice {invoice.id}: {e!s}")

        await self.session.flush()
        return results

    async def _send_dunning_notification(self, invoice: Invoice, stage: DunningStage) -> None:
        """Send a dunning notification email (best effort, non-blocking).

        Looks up the subscription owner's email and sends the appropriate
        template.  Failures are logged at debug level and do not raise,
        so the dunning workflow never breaks on a missing/invalid email.
        """
        try:
            from apps.auth.models import User
            from apps.email.service import EmailService

            # Resolve subscription owner
            result = await self.session.execute(
                select(Subscription).where(Subscription.id == invoice.subscription_id)
            )
            subscription = result.scalar_one_or_none()
            if not subscription or not subscription.user_id:
                return

            user_result = await self.session.execute(
                select(User).where(User.id == subscription.user_id)
            )
            user = user_result.scalar_one_or_none()
            if not user or not user.email:
                return

            email_svc = EmailService(db=self.session)

            if stage == DunningStage.FINAL:
                # Final warning before suspension — use payment_failed template
                await email_svc.send_payment_failed(
                    to=user.email,
                    name=user.name or "User",
                    error_message="Final attempt before suspension. Please update your payment method.",
                    invoice_id=str(invoice.id),
                    amount=str(invoice.total),
                )
            else:
                # Use subscription confirmation template as a gentle reminder
                # (a dedicated dunning_reminder template is a follow-up improvement)
                plan_name = subscription.plan_name or "your plan"
                await email_svc.send_subscription_confirmation(
                    to=user.email,
                    name=user.name or "User",
                    plan_name=plan_name,
                )

            logger.info(
                "Dunning notification sent for invoice %s (stage %s) to %s",
                invoice.id,
                stage.name,
                user.email,
            )
        except Exception:
            logger.debug(
                "Failed to send dunning notification for invoice %s",
                invoice.id,
                exc_info=True,
            )
