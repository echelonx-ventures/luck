"""Usage tracking and limit enforcement for billing plans."""

from datetime import UTC, datetime

from apps.billing.middleware import check_feature_access
from apps.billing.models import (
    BillingInterval,
    Subscription,
    SubscriptionStatus,
    UsageRecord,
)
from apps.tenant.models import Tenant
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class UsageTracker:
    """Track and enforce usage limits for billing plans."""

    # Standard metric names
    METRIC_CHARTS_CREATED = "charts_created"
    METRIC_REPORTS_GENERATED = "reports_generated"
    METRIC_API_CALLS = "api_calls"
    METRIC_AI_CHAT_MESSAGES = "ai_chat_messages"
    METRIC_MATCHMAKING_REQUESTS = "matchmaking_requests"
    METRIC_PREDICTIONS_REQUESTED = "predictions_requested"

    def __init__(self, session: AsyncSession):
        self.session = session

    async def record_usage(
        self,
        tenant: Tenant,
        metric_name: str,
        quantity: int = 1,
        timestamp: datetime | None = None,
        reference_id: str | None = None,
        reference_type: str | None = None,
    ) -> UsageRecord:
        """
        Record usage for a tenant's active subscription.

        Args:
            tenant: The tenant recording usage
            metric_name: Name of the metric (e.g., "charts_created")
            quantity: Amount to increment (default 1)
            timestamp: When the usage occurred (default now)
            reference_id: Optional reference ID (e.g., chart_id)
            reference_type: Optional reference type (e.g., "chart")

        Returns:
            The created UsageRecord
        """
        # Get active subscription
        result = await self.session.execute(
            select(Subscription)
            .where(
                Subscription.tenant_id == tenant.id,
                Subscription.status.in_([SubscriptionStatus.active, SubscriptionStatus.trialing]),
            )
        )
        subscription = result.scalar_one_or_none()

        if not subscription:
            # No active subscription - still record for tracking but don't bill
            # Use a dummy subscription or just track in usage_records without subscription_id
            # For now, we'll skip if no subscription
            return None

        timestamp = timestamp or datetime.now(UTC)

        # Determine billing period
        period_start = (
            subscription.current_period_start
            or timestamp.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        )
        if subscription.plan and subscription.plan.interval == BillingInterval.month:
            if period_start.month == 12:
                period_end = period_start.replace(year=period_start.year + 1, month=1)
            else:
                period_end = period_start.replace(month=period_start.month + 1)
        else:
            period_end = period_start.replace(year=period_start.year + 1)

        usage = UsageRecord(
            subscription_id=subscription.id,
            tenant_id=tenant.id,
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

        return usage

    async def get_current_usage(
        self,
        tenant: Tenant,
        metric_name: str,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
    ) -> int:
        """
        Get current usage for a metric in the current billing period.
        """
        result = await self.session.execute(
            select(Subscription)
            .where(
                Subscription.tenant_id == tenant.id,
                Subscription.status.in_([SubscriptionStatus.active, SubscriptionStatus.trialing]),
            )
        )
        subscription = result.scalar_one_or_none()

        if not subscription:
            return 0

        # Default to current period
        if not period_start:
            period_start = (
                subscription.current_period_start
                or datetime.now(UTC).replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0
                )
            )
        if not period_end:
            period_end = subscription.current_period_end or datetime.now(UTC)

        result = await self.session.execute(
            select(func.sum(UsageRecord.quantity)).where(
                and_(
                    UsageRecord.subscription_id == subscription.id,
                    UsageRecord.metric_name == metric_name,
                    UsageRecord.timestamp >= period_start,
                    UsageRecord.timestamp <= period_end,
                )
            )
        )
        return result.scalar() or 0

    async def check_limit(
        self,
        tenant: Tenant,
        metric_name: str,
    ) -> tuple[bool, int | None, int | None]:
        """
        Check if tenant has exceeded limit for a metric.

        Returns:
            tuple: (allowed, current_usage, limit) where limit is -1 for unlimited
        """
        # Get plan features to find limit
        has_access, limit = await check_feature_access(tenant, metric_name, self.session)

        if not has_access:
            return False, 0, limit

        if limit == -1 or limit is None:
            return True, 0, limit  # Unlimited

        current = await self.get_current_usage(tenant, metric_name)

        return current < limit, current, limit

    async def increment_and_check(
        self,
        tenant: Tenant,
        metric_name: str,
        quantity: int = 1,
        reference_id: str | None = None,
        reference_type: str | None = None,
    ) -> tuple[bool, UsageRecord]:
        """
        Increment usage and check if within limits.

        Returns:
            tuple: (allowed, usage_record) - allowed is False if limit exceeded
        """
        allowed, _current, _limit = await self.check_limit(tenant, metric_name)

        if not allowed:
            return False, None

        usage = await self.record_usage(
            tenant=tenant,
            metric_name=metric_name,
            quantity=quantity,
            reference_id=reference_id,
            reference_type=reference_type,
        )

        return True, usage


# Convenience functions for common usage tracking

async def track_chart_creation(
    session: AsyncSession,
    tenant: Tenant,
    chart_id: str,
) -> tuple[bool, UsageRecord | None]:
    """Track a chart creation event."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_CHARTS_CREATED,
        reference_id=chart_id,
        reference_type="chart",
    )


async def track_report_generation(
    session: AsyncSession,
    tenant: Tenant,
    report_id: str,
) -> tuple[bool, UsageRecord | None]:
    """Track a report generation event."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_REPORTS_GENERATED,
        reference_id=report_id,
        reference_type="report",
    )


async def track_api_call(
    session: AsyncSession,
    tenant: Tenant,
    endpoint: str,
) -> tuple[bool, UsageRecord | None]:
    """Track an API call."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_API_CALLS,
        reference_id=endpoint,
        reference_type="api_endpoint",
    )


async def track_ai_chat_message(
    session: AsyncSession,
    tenant: Tenant,
    conversation_id: str,
) -> tuple[bool, UsageRecord | None]:
    """Track an AI chat message."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_AI_CHAT_MESSAGES,
        reference_id=conversation_id,
        reference_type="conversation",
    )


async def track_matchmaking_request(
    session: AsyncSession,
    tenant: Tenant,
    match_id: str,
) -> tuple[bool, UsageRecord | None]:
    """Track a matchmaking request."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_MATCHMAKING_REQUESTS,
        reference_id=match_id,
        reference_type="matchmaking",
    )


async def track_prediction_request(
    session: AsyncSession,
    tenant: Tenant,
    prediction_id: str,
) -> tuple[bool, UsageRecord | None]:
    """Track a prediction request."""
    tracker = UsageTracker(session)
    return await tracker.increment_and_check(
        tenant=tenant,
        metric_name=UsageTracker.METRIC_PREDICTIONS_REQUESTED,
        reference_id=prediction_id,
        reference_type="prediction",
    )
