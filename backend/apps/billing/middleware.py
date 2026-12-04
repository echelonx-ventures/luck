"""Billing feature access middleware for plan-gated features."""

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.database import get_db
from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from apps.tenant.models import Tenant
from apps.billing.models import Subscription, BillingPlan, SubscriptionStatus


class FeatureAccess:
    """Feature names that can be gated by billing plans."""

    # Chart features
    CREATE_CHART = "create_chart"
    UNLIMITED_CHARTS = "unlimited_charts"
    ADVANCED_CHARTS = "advanced_charts"

    # Report features
    GENERATE_REPORT = "generate_report"
    UNLIMITED_REPORTS = "unlimited_reports"
    PDF_REPORTS = "pdf_reports"
    WHITE_LABEL_REPORTS = "white_label_reports"
    MULTI_LANG_REPORTS = "multi_lang_reports"

    # Prediction features
    TRANSITS = "transits"
    DASHA = "dasha"
    YOGAS = "yogas"
    MATCHMAKING = "matchmaking"
    PRIORITY_MATCHMAKING = "priority_matchmaking"
    YEARLY_PREDICTIONS = "yearly_predictions"

    # API features
    API_ACCESS = "api_access"
    UNLIMITED_API = "unlimited_api"

    # AI features
    AI_CHAT = "ai_chat"
    UNLIMITED_AI_CHAT = "unlimited_ai_chat"

    # Marketplace features
    BOOK_ASTROLOGER = "book_astrologer"

    # Admin features
    TENANT_MANAGEMENT = "tenant_management"
    BILLING_OVERSIGHT = "billing_oversight"


# Feature limits per plan (defined in plan.features JSON)
DEFAULT_FEATURE_LIMITS = {
    "free": {
        FeatureAccess.CREATE_CHART: True,
        FeatureAccess.UNLIMITED_CHARTS: False,
        FeatureAccess.ADVANCED_CHARTS: False,
        FeatureAccess.GENERATE_REPORT: True,
        FeatureAccess.UNLIMITED_REPORTS: False,
        FeatureAccess.PDF_REPORTS: False,
        FeatureAccess.WHITE_LABEL_REPORTS: False,
        FeatureAccess.MULTI_LANG_REPORTS: False,
        FeatureAccess.TRANSITS: True,
        FeatureAccess.DASHA: True,
        FeatureAccess.YOGAS: True,
        FeatureAccess.MATCHMAKING: True,
        FeatureAccess.PRIORITY_MATCHMAKING: False,
        FeatureAccess.YEARLY_PREDICTIONS: False,
        FeatureAccess.API_ACCESS: False,
        FeatureAccess.UNLIMITED_API: False,
        FeatureAccess.AI_CHAT: True,
        FeatureAccess.UNLIMITED_AI_CHAT: False,
        FeatureAccess.BOOK_ASTROLOGER: False,
        # Limits - use metric names for consistency with UsageTracker
        "charts_created": 5,
        "reports_generated": 2,
        "api_calls": 0,
        "ai_chat_messages": 5,
        "matchmaking_requests": 3,
        "predictions_requested": 10,
    },
    "pro": {
        FeatureAccess.CREATE_CHART: True,
        FeatureAccess.UNLIMITED_CHARTS: True,
        FeatureAccess.ADVANCED_CHARTS: True,
        FeatureAccess.GENERATE_REPORT: True,
        FeatureAccess.UNLIMITED_REPORTS: True,
        FeatureAccess.PDF_REPORTS: True,
        FeatureAccess.WHITE_LABEL_REPORTS: False,
        FeatureAccess.MULTI_LANG_REPORTS: True,
        FeatureAccess.TRANSITS: True,
        FeatureAccess.DASHA: True,
        FeatureAccess.YOGAS: True,
        FeatureAccess.MATCHMAKING: True,
        FeatureAccess.PRIORITY_MATCHMAKING: True,
        FeatureAccess.YEARLY_PREDICTIONS: True,
        FeatureAccess.API_ACCESS: True,
        FeatureAccess.UNLIMITED_API: True,
        FeatureAccess.AI_CHAT: True,
        FeatureAccess.UNLIMITED_AI_CHAT: True,
        FeatureAccess.BOOK_ASTROLOGER: True,
        # Limits
        "charts_created": -1,  # unlimited
        "reports_generated": -1,
        "api_calls": -1,
        "ai_chat_messages": -1,
        "matchmaking_requests": -1,
        "predictions_requested": -1,
    },
    "enterprise": {
        FeatureAccess.CREATE_CHART: True,
        FeatureAccess.UNLIMITED_CHARTS: True,
        FeatureAccess.ADVANCED_CHARTS: True,
        FeatureAccess.GENERATE_REPORT: True,
        FeatureAccess.UNLIMITED_REPORTS: True,
        FeatureAccess.PDF_REPORTS: True,
        FeatureAccess.WHITE_LABEL_REPORTS: True,
        FeatureAccess.MULTI_LANG_REPORTS: True,
        FeatureAccess.TRANSITS: True,
        FeatureAccess.DASHA: True,
        FeatureAccess.YOGAS: True,
        FeatureAccess.MATCHMAKING: True,
        FeatureAccess.PRIORITY_MATCHMAKING: True,
        FeatureAccess.YEARLY_PREDICTIONS: True,
        FeatureAccess.API_ACCESS: True,
        FeatureAccess.UNLIMITED_API: True,
        FeatureAccess.AI_CHAT: True,
        FeatureAccess.UNLIMITED_AI_CHAT: True,
        FeatureAccess.BOOK_ASTROLOGER: True,
        FeatureAccess.TENANT_MANAGEMENT: True,
        FeatureAccess.BILLING_OVERSIGHT: True,
        # Limits
        "charts_created": -1,
        "reports_generated": -1,
        "api_calls": -1,
        "ai_chat_messages": -1,
        "matchmaking_requests": -1,
        "predictions_requested": -1,
    },
}


async def get_tenant_plan_features(
    tenant: Tenant,
    session: AsyncSession,
) -> dict:
    """Get the feature configuration for a tenant's current plan."""
    # Get active subscription
    result = await session.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan))
        .where(
            Subscription.tenant_id == tenant.id,
            Subscription.status.in_([SubscriptionStatus.active, SubscriptionStatus.trialing]),
        )
    )
    subscription = result.scalar_one_or_none()

    if not subscription or not subscription.plan:
        # Return free tier defaults
        return DEFAULT_FEATURE_LIMITS["free"].copy()

    plan = subscription.plan
    plan_name = plan.name.lower()

    # Start with defaults for the plan tier
    if "enterprise" in plan_name:
        features = DEFAULT_FEATURE_LIMITS["enterprise"].copy()
    elif "pro" in plan_name or "premium" in plan_name:
        features = DEFAULT_FEATURE_LIMITS["pro"].copy()
    else:
        features = DEFAULT_FEATURE_LIMITS["free"].copy()

    # Override with plan-specific features from database
    if plan.features:
        features.update(plan.features)

    return features


async def check_feature_access(
    tenant: Tenant,
    feature: str,
    session: AsyncSession,
) -> tuple[bool, Optional[int]]:
    """
    Check if tenant has access to a feature.

    Returns:
        tuple: (has_access, limit) where limit is -1 for unlimited,
               or a positive integer for the limit, or None if no limit
    """
    features = await get_tenant_plan_features(tenant, session)

    has_access = features.get(feature, False)

    # Map feature to its limit key (using metric names)
    limit_key_map = {
        FeatureAccess.CREATE_CHART: "charts_created",
        FeatureAccess.UNLIMITED_CHARTS: "charts_created",
        FeatureAccess.GENERATE_REPORT: "reports_generated",
        FeatureAccess.UNLIMITED_REPORTS: "reports_generated",
        FeatureAccess.API_ACCESS: "api_calls",
        FeatureAccess.UNLIMITED_API: "api_calls",
        FeatureAccess.AI_CHAT: "ai_chat_messages",
        FeatureAccess.UNLIMITED_AI_CHAT: "ai_chat_messages",
        FeatureAccess.MATCHMAKING: "matchmaking_requests",
        FeatureAccess.PRIORITY_MATCHMAKING: "matchmaking_requests",
        FeatureAccess.YEARLY_PREDICTIONS: "predictions_requested",
    }

    limit_key = limit_key_map.get(feature)
    limit_value = features.get(limit_key) if limit_key else None

    return has_access, limit_value


async def require_feature(
    feature: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> User:
    """
    Dependency that checks if the current user's tenant has access to a feature.
    Raises 403 if access is denied.
    """
    # Get tenant
    result = await session.execute(
        select(Tenant).where(Tenant.id == user.tenant_id)
    )
    tenant = result.scalar_one_or_none()

    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )

    has_access, limit = await check_feature_access(tenant, feature, session)

    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Feature '{feature}' requires a higher tier plan",
        )

    # Store limit info in request state for downstream use
    # (This would need Request object, so we skip for now)

    return user


def require_feature_factory(feature: str):
    """Factory to create a feature-specific dependency."""
    async def _check(
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db),
    ) -> User:
        return await require_feature(feature, user, session)
    return _check


# Pre-built dependencies for common features
require_chart_creation = require_feature_factory(FeatureAccess.CREATE_CHART)
require_report_generation = require_feature_factory(FeatureAccess.GENERATE_REPORT)
require_pdf_reports = require_feature_factory(FeatureAccess.PDF_REPORTS)
require_matchmaking = require_feature_factory(FeatureAccess.MATCHMAKING)
require_api_access = require_feature_factory(FeatureAccess.API_ACCESS)
require_ai_chat = require_feature_factory(FeatureAccess.AI_CHAT)
require_unlimited_charts = require_feature_factory(FeatureAccess.UNLIMITED_CHARTS)
require_unlimited_reports = require_feature_factory(FeatureAccess.UNLIMITED_REPORTS)
require_unlimited_api = require_feature_factory(FeatureAccess.UNLIMITED_API)
require_unlimited_ai_chat = require_feature_factory(FeatureAccess.UNLIMITED_AI_CHAT)
require_white_label = require_feature_factory(FeatureAccess.WHITE_LABEL_REPORTS)
require_yearly_predictions = require_feature_factory(FeatureAccess.YEARLY_PREDICTIONS)
require_priority_matchmaking = require_feature_factory(FeatureAccess.PRIORITY_MATCHMAKING)
