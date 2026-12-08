"""Tests for login rate-limit enforcement (DEP21).

Requirements:
- Repeated login attempts from the same IP must return 429 after the limit
- The limiter must be wired on /api/v1/auth/login
- The sliding window logic must correctly enforce the limit
- The rate limit headers must be present on responses
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestRateLimiterWiring:
    """The rate limiter must be mounted on auth endpoints."""

    def test_limiter_paths_include_login(self):
        from core.rate_limiter import RateLimitMiddleware

        middleware = RateLimitMiddleware(app=MagicMock())
        assert "/api/v1/auth/login" in middleware.paths

    def test_limiter_paths_include_register(self):
        from core.rate_limiter import RateLimitMiddleware

        middleware = RateLimitMiddleware(app=MagicMock())
        assert "/api/v1/auth/register" in middleware.paths


class TestRateLimiterLogic:
    """The sliding window must enforce the limit correctly."""

    def test_allows_under_limit(self):
        from core.rate_limiter import _SlidingWindow

        window = _SlidingWindow(max_requests=3, window_sec=60)
        assert window.allow() is True
        assert window.allow() is True
        assert window.allow() is True

    def test_blocks_over_limit(self):
        from core.rate_limiter import _SlidingWindow

        window = _SlidingWindow(max_requests=3, window_sec=60)
        window.allow()
        window.allow()
        window.allow()
        assert window.allow() is False

    def test_remaining_decreases(self):
        from core.rate_limiter import _SlidingWindow

        window = _SlidingWindow(max_requests=5, window_sec=60)
        assert window.remaining == 5
        window.allow()
        assert window.remaining == 4
        window.allow()
        assert window.remaining == 3


class TestRateLimitMiddleware429:
    """The middleware must return 429 when the limit is exceeded."""

    @pytest.mark.asyncio
    async def test_returns_429_after_limit_exceeded(self):
        """Fire N login requests and assert 429 after the limit."""
        from core.rate_limiter import _limiter, RateLimitMiddleware
        from fastapi import FastAPI, Request, Response
        from fastapi.responses import JSONResponse
        from httpx import AsyncClient, ASGITransport

        # Reset the limiter state and set a low limit
        _limiter.reset_cache()
        _limiter._enabled = True
        _limiter._max_req = 3
        _limiter._loaded = True

        # Mock _load_config to avoid DB access and preserve our settings
        async def _fake_load_config(request=None):
            pass  # Do nothing — keep _max_req=3, _enabled=True

        with patch.object(_limiter, "_load_config", side_effect=_fake_load_config):
            app = FastAPI()

            @app.post("/api/v1/auth/login")
            async def login():
                return JSONResponse({"access_token": "fake"})

            # Add the middleware — it uses the module-level _limiter singleton
            app.add_middleware(RateLimitMiddleware, paths=["/api/v1/auth/login"])

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                responses = []
                for _ in range(5):
                    resp = await client.post("/api/v1/auth/login")
                    responses.append(resp)

        status_codes = [r.status_code for r in responses]
        assert status_codes[:3] == [200, 200, 200], f"First 3 should be 200, got {status_codes}"
        assert status_codes[3] == 429, f"4th should be 429, got {status_codes}"
        assert status_codes[4] == 429, f"5th should be 429, got {status_codes}"

        _limiter.reset_cache()

    @pytest.mark.asyncio
    async def test_rate_limit_headers_present(self):
        """Responses must include X-RateLimit-Remaining and X-RateLimit-Reset."""
        from core.rate_limiter import _limiter, RateLimitMiddleware
        from fastapi import FastAPI
        from fastapi.responses import JSONResponse
        from httpx import AsyncClient, ASGITransport

        _limiter.reset_cache()
        _limiter._enabled = True
        _limiter._max_req = 10
        _limiter._loaded = True

        async def _fake_load_config(request=None):
            pass  # Do nothing

        with patch.object(_limiter, "_load_config", side_effect=_fake_load_config):
            app = FastAPI()

            @app.post("/api/v1/auth/login")
            async def login():
                return JSONResponse({"access_token": "fake"})

            app.add_middleware(RateLimitMiddleware, paths=["/api/v1/auth/login"])

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                resp = await client.post("/api/v1/auth/login")

        assert "x-ratelimit-remaining" in resp.headers
        assert "x-ratelimit-reset" in resp.headers

        _limiter.reset_cache()