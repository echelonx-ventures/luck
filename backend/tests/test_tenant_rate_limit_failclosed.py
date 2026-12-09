"""Tests for the tenant-aware rate limit middleware.

Requirements under test:
- Pre-auth routes (login/register) have NO tenant context (the tenant is
  only known after credentials succeed), so a tenant-scoped config must
  degrade to IP scoping instead of failing open.
- With fail-closed enabled (the production default) a Redis outage must
  refuse sensitive pre-auth requests (503); with it disabled (test rig)
  requests pass through.
- Tenant-scoped requests with a tenant_id are still tenant-scoped.
- Enforcement still returns 429 after the budget is exhausted.
"""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from httpx import ASGITransport, AsyncClient

from core.redis_rate_limiter import RateLimitConfig, RedisRateLimiter
from core.tenant_rate_limit_middleware import TenantRateLimitMiddleware

_OK = (True, 99, 9_999_999_999)
_DOWN = ConnectionError("redis down")


def _make_app(config: RateLimitConfig) -> FastAPI:
    app = FastAPI()

    @app.post("/api/v1/auth/login")
    async def login():
        return JSONResponse({"ok": True})

    @app.post("/api/v1/auth/register")
    async def register():
        return JSONResponse({"ok": True})

    @app.get("/api/v1/charts")
    async def charts():
        return JSONResponse({"ok": True})

    app.add_middleware(
        TenantRateLimitMiddleware,
        paths=["/api/v1/auth/login", "/api/v1/auth/register"],
        default_config=config,
    )
    return app


class TestPreAuthFallback:
    """Pre-auth routes must never fail open — they fall back to IP scope."""

    @pytest.mark.asyncio
    async def test_login_without_tenant_is_scoped_by_ip(self):
        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")
        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "is_allowed", new=AsyncMock(return_value=_OK)
            ) as mock_allowed:
                resp = await client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 200
        kwargs = mock_allowed.call_args.kwargs
        # tenant scope with no tenant_id must degrade to ip scope
        assert kwargs["config"].scope == "ip"
        assert kwargs["identifier"].startswith("ip:")

    @pytest.mark.asyncio
    async def test_register_without_tenant_is_scoped_by_ip(self):
        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")
        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "is_allowed", new=AsyncMock(return_value=_OK)
            ) as mock_allowed:
                resp = await client.post("/api/v1/auth/register", json={})
        assert resp.status_code == 200
        assert mock_allowed.call_args.kwargs["config"].scope == "ip"

    @pytest.mark.asyncio
    async def test_tenant_request_keeps_tenant_scope(self):
        """When the tenant middleware set state.tenant_id, tenant scope holds.

        The real TenantMiddleware sets state.tenant_id after authentication;
        here an inner BaseHTTPMiddleware (registered after the limiter, so it
        runs first) plays that role.
        """
        from starlette.middleware.base import BaseHTTPMiddleware

        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")

        class SetTenant(BaseHTTPMiddleware):
            async def dispatch(self, request, call_next):
                request.state.tenant_id = 7
                return await call_next(request)

        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
            app.add_middleware(SetTenant)
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                with patch.object(
                    RedisRateLimiter, "is_allowed", new=AsyncMock(return_value=_OK)
                ) as mock_allowed:
                    resp = await client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 200
        assert mock_allowed.call_args.kwargs["tenant_id"] == 7
        assert mock_allowed.call_args.kwargs["config"].scope == "tenant"


class TestLimiterOutageBehaviour:
    """The limiter itself decides fail-open vs fail-closed on Redis outage."""

    @pytest.mark.asyncio
    async def test_fail_closed_raises_when_disabled_redis(self):
        limiter = RedisRateLimiter(fail_closed_on_outage=True)
        with patch.object(
            RedisRateLimiter, "_get_client",
            new=AsyncMock(side_effect=_DOWN),
        ):
            with pytest.raises(ConnectionError):
                await limiter.is_allowed(
                    identifier="ip:1.2.3.4",
                    config=RateLimitConfig(
                        max_requests=5, window_seconds=60, scope="ip", sensitive=True
                    ),
                )

    @pytest.mark.asyncio
    async def test_sensitive_raises_when_toggle_on(self):
        """With the production toggle on, sensitive paths fail closed."""
        limiter = RedisRateLimiter(fail_closed_on_outage=True)
        with patch.object(
            RedisRateLimiter, "_get_client",
            new=AsyncMock(side_effect=_DOWN),
        ):
            with pytest.raises(ConnectionError):
                await limiter.is_allowed(
                    identifier="ip:1.2.3.4",
                    config=RateLimitConfig(
                        max_requests=5, window_seconds=60, scope="ip", sensitive=True
                    ),
                )

    @pytest.mark.asyncio
    async def test_sensitive_allows_when_toggle_off(self):
        """With the toggle off (no-Redis test rig) even sensitive paths
        fail open, so the rest of the suite can run without Redis."""
        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch.object(
            RedisRateLimiter, "_get_client",
            new=AsyncMock(side_effect=_DOWN),
        ):
            allowed, _rem, _reset = await limiter.is_allowed(
                identifier="ip:1.2.3.4",
                config=RateLimitConfig(
                    max_requests=5, window_seconds=60, scope="ip", sensitive=True
                ),
            )
        assert allowed is True

    @pytest.mark.asyncio
    async def test_non_sensitive_allows_when_toggle_off(self):
        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch.object(
            RedisRateLimiter, "_get_client",
            new=AsyncMock(side_effect=_DOWN),
        ):
            allowed, _rem, _reset = await limiter.is_allowed(
                identifier="ip:1.2.3.4",
                config=RateLimitConfig(
                    max_requests=5, window_seconds=60, scope="ip"
                ),
            )
        assert allowed is True

    @pytest.mark.asyncio
    async def test_middleware_503_when_limiter_raises(self):
        """Middleware maps a limiter exception on sensitive paths to 503."""
        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")
        limiter = RedisRateLimiter(fail_closed_on_outage=True)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "is_allowed",
                new=AsyncMock(side_effect=_DOWN),
            ):
                resp = await client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 503
        assert "Rate limiting temporarily unavailable" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_middleware_allows_when_toggle_off(self):
        """With the toggle off (test rig) an outage must not block auth."""
        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")
        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "_get_client",
                new=AsyncMock(side_effect=_DOWN),
            ):
                resp = await client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 200


class TestFailOpenOnNonSensitivePaths:
    """Non-auth paths keep the fail-open behaviour (availability)."""

    @pytest.mark.asyncio
    async def test_unconfigured_path_passes_through(self):
        config = RateLimitConfig(max_requests=100, window_seconds=60, scope="tenant")
        limiter = RedisRateLimiter(fail_closed_on_outage=True)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "_get_client",
                new=AsyncMock(side_effect=_DOWN),
            ):
                resp = await client.get("/api/v1/charts")
        assert resp.status_code == 200


class TestEnforcementStillWorks:
    """The IP fallback must still actually enforce limits (not a no-op)."""

    @pytest.mark.asyncio
    async def test_limit_enforced_returns_429(self):
        config = RateLimitConfig(max_requests=3, window_seconds=60, scope="tenant")

        # In-memory fake with per-identifier budget so the middleware's
        # sliding-window contract is honoured without a Redis server.
        budgets: dict[str, int] = {}

        async def fake_is_allowed(self, **kwargs):
            key = kwargs.get("identifier") or str(kwargs.get("tenant_id"))
            budget = budgets.setdefault(key, config.max_requests)
            if budget <= 0:
                return False, 0, 9_999_999_999
            budgets[key] = budget - 1
            return True, budget - 1, 9_999_999_999

        limiter = RedisRateLimiter(fail_closed_on_outage=False)
        with patch(
            "core.tenant_rate_limit_middleware.get_redis_rate_limiter",
            return_value=limiter,
        ):
            app = _make_app(config)
        transport = ASGITransport(app=app)
        codes = []
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch.object(
                RedisRateLimiter, "is_allowed", new=fake_is_allowed
            ):
                for _ in range(5):
                    resp = await client.post("/api/v1/auth/login", json={})
                    codes.append(resp.status_code)
        assert codes[:3] == [200, 200, 200], codes
        assert codes[3] == 429, codes
        assert codes[4] == 429, codes