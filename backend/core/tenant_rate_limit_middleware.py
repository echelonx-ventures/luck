"""Tenant-aware rate limiting middleware with Redis backend.

Extends the basic rate limiter with tenant context from the request.
"""

from __future__ import annotations

import dataclasses
import time

from core.redis_rate_limiter import RateLimitConfig, get_redis_rate_limiter
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class TenantRateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with tenant isolation.

    Reads rate limit configuration from PlatformSetting and applies
    tenant-scoped limits using Redis backend.

    Paths can be configured with different limits and scopes.
    """

    def __init__(
        self,
        app,
        paths: list[str] | None = None,
        default_config: RateLimitConfig | None = None,
        path_configs: dict[str, RateLimitConfig] | None = None,
    ) -> None:
        super().__init__(app)
        self.paths = paths or [
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
        ]
        self.default_config = default_config or RateLimitConfig(
            max_requests=60,
            window_seconds=60,
            scope="tenant",
        )
        self.path_configs = path_configs or {}
        # Resolve the limiter per request so test patches of
        # get_redis_rate_limiter take effect (and so the singleton's
        # construction-time fail-closed flag reflects settings at use time).
        self._config_loaded = False

    def _get_tenant_id(self, request: Request) -> int | None:
        """Extract tenant ID from request state (set by tenant middleware)."""
        return getattr(request.state, "tenant_id", None)

    def _get_user_id(self, request: Request) -> int | None:
        """Extract user ID from request state (set by auth middleware)."""
        user = getattr(request.state, "user", None)
        if user and hasattr(user, "id"):
            return user.id
        return None

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    @staticmethod
    def _is_sensitive(path: str) -> bool:
        """True for paths where a rate-limit failure must fail closed.

        Pre-auth endpoints (login, register, refresh, password reset) are
        the brute-force targets: if the limiter cannot check its budget,
        requests must be refused, not waved through.
        """
        sensitive_prefixes = (
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
            "/api/v1/auth/forgot",
            "/api/v1/auth/reset",
            "/api/v1/auth/2fa",
        )
        return any(path.startswith(p) for p in sensitive_prefixes)

    def _match_path(self, path: str) -> tuple[bool, RateLimitConfig]:
        """Check if path matches rate limit rules and return config."""
        for pattern, config in self.path_configs.items():
            if path.startswith(pattern) or path == pattern:
                return True, config

        for pattern in self.paths:
            if path.startswith(pattern) or path == pattern:
                return True, self.default_config

        return False, self.default_config

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # Check if path should be rate limited
        should_limit, config = self._match_path(path)
        if not should_limit:
            return await call_next(request)

        # Get identifiers
        tenant_id = self._get_tenant_id(request)
        user_id = self._get_user_id(request)
        client_ip = self._get_client_ip(request)

        # Pre-auth routes carry no tenant context (the tenant is resolved
        # only after credentials succeed). Scope them by IP instead of
        # failing open — that is exactly where brute-force protection
        # matters.
        scope = config.scope
        if scope == "tenant" and not tenant_id:
            scope = "ip"
            config = dataclasses.replace(config, scope="ip")

        # Mark pre-auth paths as sensitive so a rate-limiter outage fails
        # closed (brute-force protection must not disappear with Redis).
        if self._is_sensitive(request.url.path):
            config = dataclasses.replace(config, sensitive=True)

        # Use user_id if available, otherwise IP
        identifier = f"user:{user_id}" if user_id else f"ip:{client_ip}"

        try:
            allowed, remaining, reset_time = await get_redis_rate_limiter().is_allowed(
                identifier=identifier,
                tenant_id=tenant_id,
                user_id=user_id,
                config=config,
            )
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Rate limiter error: {e}")
            # The limiter only raises when it decided to fail closed
            # (sensitive path + fail_closed_on_outage enabled); when the
            # toggle is off it returns allowed=True internally, so an
            # exception reaching here always means fail closed. Refuse the
            # request instead of skipping the check.
            return JSONResponse(
                status_code=503,
                content={
                    "detail": (
                        "Rate limiting temporarily unavailable. "
                        "Please retry shortly."
                    ),
                    "error": "rate_limiter_unavailable",
                },
                headers={
                    "Retry-After": "5",
                    "X-RateLimit-Limit": "unavailable",
                    "X-RateLimit-Remaining": "unavailable",
                },
            )

        response: Response
        if allowed:
            response = await call_next(request)
        else:
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Try again later.",
                    "retry_after": reset_time - int(time.time()),
                },
            )

        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(config.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_time)
        if tenant_id:
            response.headers["X-RateLimit-Tenant"] = str(tenant_id)

        return response


def create_tenant_rate_limit_middleware(
    app,
    paths: list[str] | None = None,
    default_limit: int = 60,
    default_window: int = 60,
    default_scope: str = "tenant",
) -> TenantRateLimitMiddleware:
    """Factory to create tenant rate limit middleware with simple config."""
    default_config = RateLimitConfig(
        max_requests=default_limit,
        window_seconds=default_window,
        scope=default_scope,
    )
    return TenantRateLimitMiddleware(app, paths=paths, default_config=default_config)
