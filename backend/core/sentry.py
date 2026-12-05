"""Sentry integration (O5).

Provides:
- Sentry SDK initialization with FastAPI integration
- Automatic error capturing with context
- Transaction tracing
- Custom tags for tenant/user context
- Filtering and sampling configuration
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from core.config import settings

if TYPE_CHECKING:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
    from sentry_sdk.integrations.logging import LoggingIntegration
    from sentry_sdk.integrations.redis import RedisIntegration
    from sentry_sdk.integrations.httpx import HttpxIntegration


_sentry_initialized = False


def init_sentry(
    dsn: str | None = None,
    environment: str | None = None,
    sample_rate: float = 1.0,
    traces_sample_rate: float = 0.1,
    profiles_sample_rate: float = 0.1,
    enable_tracing: bool = True,
    debug: bool = False,
) -> bool:
    """Initialize Sentry SDK.

    Args:
        dsn: Sentry DSN (can be set via LUCK_SENTRY_DSN env var)
        environment: Environment name (production, staging, development)
        sample_rate: Error event sample rate (0.0 to 1.0)
        traces_sample_rate: Transaction trace sample rate (0.0 to 1.0)
        profiles_sample_rate: Profiling sample rate (0.0 to 1.0)
        enable_tracing: Enable transaction tracing
        debug: Enable Sentry debug mode

    Returns:
        True if Sentry was initialized, False otherwise
    """
    global _sentry_initialized

    if _sentry_initialized:
        return True

    # Get DSN from settings or parameter
    sentry_dsn = dsn or getattr(settings, "sentry_dsn", "") or ""
    if not sentry_dsn:
        logging.info("Sentry DSN not configured, skipping initialization")
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration
        from sentry_sdk.integrations.redis import RedisIntegration
        from sentry_sdk.integrations.httpx import HttpxIntegration
    except ImportError:
        logging.warning("sentry-sdk not installed, skipping initialization")
        return False

    # Determine environment
    env = environment or ("production" if not settings.debug else "development")

    # Configure logging integration
    logging_integration = LoggingIntegration(
        level=logging.INFO,        # Capture info and above as breadcrumbs
        event_level=logging.ERROR  # Send errors as events
    )

    # Initialize Sentry
    sentry_sdk.init(
        dsn=sentry_dsn,
        environment=env,
        release=settings.app_version,
        sample_rate=sample_rate,
        traces_sample_rate=traces_sample_rate if enable_tracing else 0.0,
        profiles_sample_rate=profiles_sample_rate,
        debug=debug,
        attach_stacktrace=True,
        send_default_pii=False,  # Don't send PII by default
        max_breadcrumbs=50,
        integrations=[
            FastApiIntegration(transaction_style="endpoint"),
            StarletteIntegration(transaction_style="endpoint"),
            SqlalchemyIntegration(),
            RedisIntegration(),
            HttpxIntegration(),
            logging_integration,
        ],
        # Before send hook for filtering/modifying events
        before_send=_before_send,
        # Before send transaction hook
        before_send_transaction=_before_send_transaction,
    )

    _sentry_initialized = True
    logging.info("Sentry initialized for environment: %s", env)
    return True


def _before_send(event, hint):
    """Filter/modify events before sending to Sentry."""
    # Don't send events in development unless explicitly enabled
    if settings.debug and not getattr(settings, "sentry_debug", False):
        return None

    # Filter out specific exceptions
    if "exc_info" in hint:
        exc_type, exc_value, _ = hint["exc_info"]
        # Don't send certain expected exceptions
        if exc_type.__name__ in {
            "HTTPException",  # FastAPI HTTP exceptions
            "ValidationError",  # Pydantic validation errors
        }:
            return None

    # Add custom tags
    if "tags" not in event:
        event["tags"] = {}
    event["tags"]["app_version"] = settings.app_version

    return event


def _before_send_transaction(event, hint):
    """Filter/modify transactions before sending to Sentry."""
    # Sample health check endpoints less aggressively
    if event.get("transaction") in ["/health", "/health/live", "/health/ready", "/metrics"]:
        # Drop 90% of health check transactions
        import random
        if random.random() > 0.1:
            return None

    return event


# ---------------------------------------------------------------------------
# Context Helpers
# ---------------------------------------------------------------------------

def set_tenant_context(tenant_id: int | None = None, user_id: int | None = None) -> None:
    """Set tenant/user context for Sentry scope."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        with sentry_sdk.configure_scope() as scope:
            if tenant_id is not None:
                scope.set_tag("tenant_id", str(tenant_id))
            if user_id is not None:
                scope.set_tag("user_id", str(user_id))
    except ImportError:
        pass


def set_user_context(user_id: int, email: str | None = None, username: str | None = None) -> None:
    """Set user context for Sentry scope."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        user_data = {"id": str(user_id)}
        if email:
            user_data["email"] = email
        if username:
            user_data["username"] = username

        sentry_sdk.set_user(user_data)
    except ImportError:
        pass


def clear_user_context() -> None:
    """Clear user context from Sentry scope."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        sentry_sdk.set_user(None)
    except ImportError:
        pass


def capture_exception(exc: Exception, tenant_id: int | None = None, user_id: int | None = None, **extra) -> None:
    """Capture an exception with optional context."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        with sentry_sdk.push_scope() as scope:
            if tenant_id:
                scope.set_tag("tenant_id", str(tenant_id))
            if user_id:
                scope.set_tag("user_id", str(user_id))
            for key, value in extra.items():
                scope.set_extra(key, value)
            sentry_sdk.capture_exception(exc)
    except ImportError:
        pass


def capture_message(message: str, level: str = "info", **extra) -> None:
    """Capture a message with optional context."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        with sentry_sdk.push_scope() as scope:
            for key, value in extra.items():
                scope.set_extra(key, value)
            sentry_sdk.capture_message(message, level=level)
    except ImportError:
        pass


def add_breadcrumb(
    message: str,
    category: str = "custom",
    level: str = "info",
    data: dict | None = None,
) -> None:
    """Add a breadcrumb to the current scope."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        sentry_sdk.add_breadcrumb(
            message=message,
            category=category,
            level=level,
            data=data or {},
        )
    except ImportError:
        pass


def start_transaction(
    name: str,
    op: str = "task",
    tenant_id: int | None = None,
    user_id: int | None = None,
) -> "sentry_sdk.Transaction | None":
    """Start a Sentry transaction for custom operations."""
    if not _sentry_initialized:
        return None

    try:
        import sentry_sdk
        transaction = sentry_sdk.start_transaction(name=name, op=op)
        if tenant_id:
            transaction.set_tag("tenant_id", str(tenant_id))
        if user_id:
            transaction.set_tag("user_id", str(user_id))
        return transaction
    except ImportError:
        return None


# ---------------------------------------------------------------------------
# FastAPI Middleware for Automatic Context
# ---------------------------------------------------------------------------

class SentryContextMiddleware:
    """Middleware to automatically set Sentry context from request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Import here to avoid circular imports
        try:
            import sentry_sdk
        except ImportError:
            await self.app(scope, receive, send)
            return

        # Extract tenant/user from request state (set by TenantMiddleware)
        # This requires the request to have been processed by TenantMiddleware first

        async def send_wrapper(message):
            # Could add response context here if needed
            await send(message)

        with sentry_sdk.push_scope() as sentry_scope:
            # Add request info as tags
            if scope.get("path"):
                sentry_scope.set_tag("request_path", scope["path"])
            if scope.get("method"):
                sentry_scope.set_tag("request_method", scope["method"])

            # Request ID header
            for header_name, header_value in scope.get("headers", []):
                if header_name.decode() == "x-request-id":
                    sentry_scope.set_tag("request_id", header_value.decode())
                    break

            await self.app(scope, receive, send_wrapper)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def configure_sentry_from_settings() -> bool:
    """Configure Sentry from application settings."""
    return init_sentry(
        dsn=getattr(settings, "sentry_dsn", None),
        environment="production" if not settings.debug else "development",
        sample_rate=getattr(settings, "sentry_sample_rate", 1.0),
        traces_sample_rate=getattr(settings, "sentry_traces_sample_rate", 0.1),
        profiles_sample_rate=getattr(settings, "sentry_profiles_sample_rate", 0.1),
        enable_tracing=getattr(settings, "sentry_enable_tracing", True),
        debug=getattr(settings, "sentry_debug", False),
    )