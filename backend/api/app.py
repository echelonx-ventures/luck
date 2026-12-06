"""FastAPI application factory with lifespan, CORS, health check and request-ID middleware."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy import text

from core.config import settings
from core.database import _engine, init_db
from core.middleware import TenantMiddleware
from core.security_headers import add_security_headers_middleware
from core.logging import LoggingMiddleware, setup_logging
from core.metrics import init_metrics, generate_metrics, get_content_type
from core.sentry import configure_sentry_from_settings
from core.alerting import init_alerting, start_alert_evaluation
from core.cache_operations import create_cache_clients, close_cache_clients
from core.waf import create_waf_middleware
import logging


@asynccontextmanager
async def _lifespan(app: FastAPI):
    """Startup / shutdown: initialise database, then clean up on exit."""
    # Setup structured logging
    setup_logging()

    # Initialize metrics
    init_metrics()

    # Initialize Sentry
    configure_sentry_from_settings()

    # Initialize Alerting
    init_alerting(
        slack_webhook=settings.slack_webhook_url or None,
        pagerduty_key=settings.pagerduty_integration_key or None,
        email_recipients=settings.alert_email_recipients or None,
        webhook_url=settings.alert_webhook_url or None,
    )

    # Start alert evaluation task
    import asyncio
    eval_task = asyncio.create_task(start_alert_evaluation(interval_seconds=60))
    app.state.alert_eval_task = eval_task

    await init_db()
    app.state.engine = _engine
    # Register dependent models in SQLAlchemy's class registry (for relationships)
    from apps.auth.models import _register_dependent_models
    _register_dependent_models()
    # Seed default platform settings, roles, tenant and admin user
    try:
        from core.config import settings as cfg
        from core.database import async_session
        from core.seeder import seed_all

        async with async_session() as session:
            result = await seed_all(session, cfg)
            await session.commit()
            logging.info("Seed complete: %s", result)
    except Exception:  # noqa: BLE001
        logging.warning("Could not seed defaults", exc_info=True)

    # Initialize Redis cache clients (C1-C4)
    try:
        cache_clients = await create_cache_clients(settings)
        app.state.cache_clients = cache_clients
        logging.info("Cache clients initialized: %s", list(cache_clients.keys()))
    except Exception as e:
        logging.warning("Could not initialize cache clients: %s", e)
        app.state.cache_clients = {}

    yield
    # Cancel alert evaluation task
    eval_task = getattr(app.state, "alert_eval_task", None)
    if eval_task:
        eval_task.cancel()
        try:
            await eval_task
        except asyncio.CancelledError:
            pass

    # Close cache clients
    try:
        cache_clients = getattr(app.state, "cache_clients", {})
        await close_cache_clients(cache_clients)
    except Exception:
        pass

    # Close Redis rate limiter connections
    try:
        from core.redis_rate_limiter import close_redis_rate_limiter
        await close_redis_rate_limiter()
    except Exception:
        pass
    await app.state.engine.dispose()


def create_application() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=_lifespan,
        redirect_slashes=False,
    )

    app.add_middleware(TenantMiddleware)

    # ------------------------------------------------------------------
    # CORS
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------
    # Request-ID middleware — adds a unique ID to every request/response
    # ------------------------------------------------------------------

    class RequestIdMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next) -> Response:
            req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
            request.state.request_id = req_id
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response

    app.add_middleware(RequestIdMiddleware)

    # ------------------------------------------------------------------
    # Logging middleware (after RequestIdMiddleware so it can access request_id)
    # ------------------------------------------------------------------
    app.add_middleware(LoggingMiddleware)

    # ------------------------------------------------------------------
    # Sentry context middleware (after LoggingMiddleware)
    # ------------------------------------------------------------------
    from core.sentry import SentryContextMiddleware
    app.add_middleware(SentryContextMiddleware)

    # ------------------------------------------------------------------
    # Security Headers (CSP, HSTS, etc.)
    # ------------------------------------------------------------------
    add_security_headers_middleware(app)

    # ------------------------------------------------------------------
    # WAF (Web Application Firewall) - RL3
    # ------------------------------------------------------------------
    app.add_middleware(
        create_waf_middleware(
            enabled=not settings.debug,  # Disable in debug mode
            block_on_detection=True,
            excluded_paths=["/health", "/health/ready", "/health/live", "/metrics", "/docs", "/openapi.json", "/redoc"],
        )
    )

    # ------------------------------------------------------------------
    # Exception handlers
    # ------------------------------------------------------------------

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:  # noqa: ARG001
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:  # noqa: ARG001
        errors = []
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            })
        return JSONResponse(
            status_code=422,
            content={"detail": errors},
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_handler(request: Request, exc: ValidationError) -> JSONResponse:  # noqa: ARG001
        errors = []
        for error in exc.errors():
            errors.append({
                "field": ".".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            })
        return JSONResponse(
            status_code=422,
            content={"detail": errors},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
        import logging
        import traceback

        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        logging.exception("Unhandled exception: %s\n%s", exc, tb)
        return JSONResponse(
            status_code=500,
            content={"detail": f"{type(exc).__name__}: {exc}"},
        )

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    @app.get("/health", include_in_schema=False)
    async def health(request: Request) -> JSONResponse:
        """Basic health check - always returns ok if app is running."""
        return JSONResponse(
            content={
                "status": "ok",
                "version": settings.app_version,
                "environment": "development" if settings.debug else "production",
            }
        )

    @app.get("/health/ready", include_in_schema=False)
    async def health_ready(request: Request) -> JSONResponse:
        """Readiness check - verifies DB and Redis connectivity."""
        checks = {}
        overall_status = "ok"

        # Check database
        try:
            engine = getattr(request.app.state, "engine", None)
            if engine:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                checks["database"] = {"status": "ok", "type": engine.dialect.name}
            else:
                checks["database"] = {"status": "unknown", "error": "No engine configured"}
                overall_status = "degraded"
        except Exception as e:
            checks["database"] = {"status": "error", "error": str(e)}
            overall_status = "degraded"

        # Check Redis (if configured) - with HA support
        try:
            cache_clients = getattr(request.app.state, "cache_clients", {})
            if cache_clients and "ha" in cache_clients:
                # Use Redis HA health check
                redis_ha = cache_clients["ha"]
                health = await redis_ha.health_check()
                checks["redis"] = health
                if health.get("status") != "healthy":
                    overall_status = "degraded"
            elif hasattr(settings, "REDIS_HOST") and settings.REDIS_HOST:
                # Legacy cache
                from core.cache import cache
                if cache.is_connected:
                    await cache.ping()
                    checks["redis"] = {"status": "ok"}
                else:
                    checks["redis"] = {"status": "disconnected"}
                    overall_status = "degraded"
            else:
                checks["redis"] = {"status": "not_configured"}
        except Exception as e:
            checks["redis"] = {"status": "error", "error": str(e)}
            overall_status = "degraded"

        status_code = 200 if overall_status == "ok" else 503
        return JSONResponse(
            status_code=status_code,
            content={
                "status": overall_status,
                "version": settings.app_version,
                "environment": "development" if settings.debug else "production",
                "checks": checks,
            }
        )

    @app.get("/health/live", include_in_schema=False)
    async def health_live() -> JSONResponse:
        """Liveness check - minimal check for Kubernetes liveness probe."""
        return JSONResponse(
            content={
                "status": "ok",
                "version": settings.app_version,
            }
        )

    # ------------------------------------------------------------------
    # Prometheus metrics endpoint
    # ------------------------------------------------------------------

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(
            content=generate_metrics(),
            media_type=get_content_type(),
        )

    # ------------------------------------------------------------------
    # Router mounting
    # ------------------------------------------------------------------
    from apps.auth.router import router as auth_router
    from apps.settings.router import router as settings_router
    from apps.tenant.router import router as tenant_router
    from apps.rbac.router import router as rbac_router
    from apps.astrology.router import router as astrology_router
    from apps.astrology.matchmaking_router import router as matchmaking_router
    from apps.reports.router import router as reports_router
    from apps.chart.share_router import router as share_router
    from apps.chart.router import router as chart_router
    from apps.dasha.router import router as dasha_router
    from apps.transit.router import get_transit_router
    transit_router = get_transit_router()
    from apps.yoga.router import get_yoga_router
    yoga_router = get_yoga_router()
    from apps.auth.admin_router import router as admin_users_router
    from apps.notifications.router import router as notifications_router
    from apps.email.router import router as email_router
    from core.rate_limiter import RateLimitMiddleware
    from core.tenant_rate_limit_middleware import TenantRateLimitMiddleware
    from core.redis_rate_limiter import RateLimitConfig

    # Register exception handlers so custom AppErrors become HTTP responses
    from core.errors import register_exception_handlers
    register_exception_handlers(app)

    app.include_router(settings_router, prefix=settings.api_prefix)
    app.include_router(auth_router, prefix=settings.api_prefix)
    app.include_router(tenant_router, prefix=settings.api_prefix)
    app.include_router(rbac_router, prefix=settings.api_prefix)
    app.include_router(astrology_router, prefix=settings.api_prefix)
    app.include_router(chart_router, prefix=settings.api_prefix)
    app.include_router(dasha_router, prefix=settings.api_prefix)
    app.include_router(transit_router, prefix=settings.api_prefix)
    app.include_router(yoga_router, prefix=settings.api_prefix)
    app.include_router(admin_users_router)  # has own prefix /api/admin/users
    app.include_router(notifications_router, prefix=settings.api_prefix)
    app.include_router(email_router, prefix=settings.api_prefix)
    from apps.billing.router import router as billing_router
    app.include_router(billing_router, prefix=settings.api_prefix)
    from apps.webhooks.router import router as webhooks_router
    app.include_router(webhooks_router, prefix=settings.api_prefix)
    app.include_router(matchmaking_router, prefix=settings.api_prefix)
    app.include_router(reports_router, prefix=settings.api_prefix)
    app.include_router(share_router, prefix=settings.api_prefix)
    from apps.ai_chat.router import router as ai_chat_router
    app.include_router(ai_chat_router, prefix=settings.api_prefix)
    from apps.astrologer_marketplace.router import router as marketplace_router
    app.include_router(marketplace_router, prefix=settings.api_prefix)

    # Rate limiting on auth endpoints (legacy in-memory)
    auth_path = f"{settings.api_prefix}/auth"
    app.add_middleware(RateLimitMiddleware, paths=[f"{auth_path}/login", f"{auth_path}/register"])

    # Redis-backed tenant-scoped rate limiting (S11)
    app.add_middleware(
        TenantRateLimitMiddleware,
        paths=[
            f"{auth_path}/login",
            f"{auth_path}/register",
            f"{auth_path}/refresh",
        ],
        default_config=RateLimitConfig(
            max_requests=100,
            window_seconds=60,
            scope="tenant",
        ),
    )

    return app


app = create_application()
