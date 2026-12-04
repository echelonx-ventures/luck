"""Dunning management for failed payments and grace periods."""

from datetime import datetime, timedelta, timezone
from enum import Enum as PyEnum
from typing import Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from apps.billing.models import Invoice, InvoiceStatus, Subscription, SubscriptionStatus
from apps.tenant.models import Tenant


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
        invoice.dunning_started_at = datetime.now(timezone.utc)
        invoice.grace_period_ends_at = datetime.now(timezone.utc) + timedelta(days=DEFAULT_GRACE_PERIOD_DAYS)

        # Schedule first retry
        invoice.next_payment_attempt = self._calculate_next_attempt(DunningStage.STAGE_1)
        invoice.attempt_count = 1

        await self.session.flush()

        # TODO: Send dunning notification email
        # await self._send_dunning_notification(invoice, DunningStage.STAGE_1)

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

        # TODO: Send dunning notification email
        # await self._send_dunning_notification(invoice, next_stage)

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
        invoice.paid_at = datetime.now(timezone.utc)

        await self.session.flush()

        # TODO: Send payment success notification

        return invoice

    async def void_invoice(self, invoice: Invoice, reason: str = "Dunning exhausted") -> Invoice:
        """Void an invoice after dunning is exhausted."""
        invoice.status = InvoiceStatus.void
        invoice.voided_at = datetime.now(timezone.utc)
        invoice.meta_data = {**(invoice.meta_data or {}), "void_reason": reason}

        await self.session.flush()

        # Suspend subscription if not already suspended
        result = await self.session.execute(
            select(Subscription).where(Subscription.id == invoice.subscription_id)
        )
        subscription = result.scalar_one_or_none()
        if subscription and subscription.status not in (SubscriptionStatus.canceled, SubscriptionStatus.paused):
            subscription.status = SubscriptionStatus.canceled
            subscription.canceled_at = datetime.now(timezone.utc)
            subscription.cancellation_reason = f"Payment failed after dunning: {reason}"
            await self.session.flush()

        return invoice

    def _calculate_next_attempt(self, stage: DunningStage) -> datetime:
        """Calculate next payment attempt time for a dunning stage."""
        config = DUNNING_CONFIG.get(stage, {})
        delay_days = config.get("delay_days", 0)
        return datetime.now(timezone.utc) + timedelta(days=delay_days)

    async def _suspend_subscription(self, invoice: Invoice) -> Invoice:
        """Suspend subscription after final dunning failure."""
        result = await self.session.execute(
            select(Subscription).where(Subscription.id == invoice.subscription_id)
        )
        subscription = result.scalar_one_or_none()

        if subscription:
            subscription.status = SubscriptionStatus.past_due
            subscription.canceled_at = datetime.now(timezone.utc)
            subscription.cancellation_reason = "Payment failed after all dunning attempts"
            await self.session.flush()

        return invoice

    async def get_invoices_in_dunning(self) -> list[Invoice]:
        """Get all invoices currently in dunning that need retry."""
        now = datetime.now(timezone.utc)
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
        cutoff = datetime.now(timezone.utc) - timedelta(days=days_overdue)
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
                results["errors"].append(f"Invoice {invoice.id}: {str(e)}")

        # Advance dunning for invoices due for retry
        in_dunning = await self.get_invoices_in_dunning()
        for invoice in in_dunning:
            try:
                await self.advance_dunning(invoice)
                results["advanced_dunning"] += 1
            except Exception as e:
                results["errors"].append(f"Invoice {invoice.id}: {str(e)}")

        # Check for final stage invoices that have passed their grace period
        now = datetime.now(timezone.utc)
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
                results["errors"].append(f"Invoice {invoice.id}: {str(e)}")

        await self.session.flush()
        return results