"""Tenant-aware rate limiting middleware with Redis backend.

Extends the basic rate limiter with tenant context from the request.
"""

from __future__ import annotations

import time
from typing import Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from core.redis_rate_limiter import (
    RedisRateLimiter,
    RateLimitConfig,
    get_redis_rate_limiter,
)


class TenantRateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware with tenant isolation.

    Reads rate limit configuration from PlatformSetting and applies
    tenant-scoped limits using Redis backend.

    Paths can be configured with different limits and scopes.
    """

    def __init__(
        self,
        app,
        paths: Optional[list[str]] = None,
        default_config: Optional[RateLimitConfig] = None,
        path_configs: Optional[dict[str, RateLimitConfig]] = None,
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
        self._limiter = get_redis_rate_limiter()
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

        # Use user_id if available, otherwise IP
        identifier = f"user:{user_id}" if user_id else f"ip:{client_ip}"

        try:
            allowed, remaining, reset_time = await self._limiter.is_allowed(
                identifier=identifier,
                tenant_id=tenant_id,
                user_id=user_id,
                config=config,
            )
        except Exception as e:
            # Fail open - if Redis is unavailable, allow request but log error
            import logging
            logging.getLogger(__name__).error(f"Rate limiter error: {e}")
            response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = "0"
            response.headers["X-RateLimit-Reset"] = str(int(time.time()) + 60)
            return response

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
    paths: Optional[list[str]] = None,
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