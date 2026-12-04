"""Billing app initialization."""

from apps.billing.router import router as billing_router

__all__ = ["billing_router"]