"""In-memory sliding-window rate limiter for auth endpoints.

Reads rate limit settings from ``PlatformSetting`` at runtime so admins can
adjust limits through the Settings UI without restarting the server.

Resets on process restart — safe for stateless deployments.
"""

from __future__ import annotations

import time
from collections import defaultdict

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.middleware.base import BaseHTTPMiddleware


class _SlidingWindow:
    """Thread-safe sliding window counter for a single key."""

    __slots__ = ("_max_requests", "_timestamps", "_window_sec")

    def __init__(self, max_requests: int = 60, window_sec: int = 60) -> None:
        self._max_requests = max_requests
        self._window_sec = window_sec
        self._timestamps: list[float] = []

    def allow(self) -> bool:
        now = time.time()
        cutoff = now - self._window_sec
        # Prune older entries
        self._timestamps = [t for t in self._timestamps if t > cutoff]
        if len(self._timestamps) < self._max_requests:
            self._timestamps.append(now)
            return True
        return False

    @property
    def remaining(self) -> int:
        now = time.time()
        cutoff = now - self._window_sec
        active = sum(1 for t in self._timestamps if t > cutoff)
        return max(0, self._max_requests - active)


class _MemoryRateLimiter:
    """Seeks config from DB on first call, then caches it in-memory."""

    def __init__(self) -> None:
        self._windows: dict[str, _SlidingWindow] = defaultdict(_SlidingWindow)
        self._enabled: bool | None = None
        self._max_req: int = 60
        self._window_sec: int = 60
        self._loaded = False
        self._session_maker: async_sessionmaker[AsyncSession] | None = None

    def set_session_maker(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        """Set the session maker to use for loading config (for testing)."""
        self._session_maker = session_maker

    async def _load_config(self, request: Request | None = None) -> None:
        """Fetch rate limit settings from the PlatformSetting table."""
        if self._loaded:
            return
        try:
            from apps.settings.models import PlatformSetting

            # Use test session maker if set, otherwise try to get from request app state
            session_maker = self._session_maker
            if session_maker is None and request is not None:
                engine = getattr(request.app.state, "engine", None)
                if engine is not None:
                    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

            if session_maker is not None:
                async with session_maker() as session:
                    keys = ["rate_limit_enabled", "api_rate_limit_per_minute"]
                    result = await session.execute(
                        select(PlatformSetting).where(PlatformSetting.key.in_(keys))
                    )
                    rows = result.scalars().all()
                    for row in rows:
                        if row.key == "rate_limit_enabled":
                            self._enabled = row.value == "True"
                        elif row.key == "api_rate_limit_per_minute":
                            try:
                                self._max_req = int(row.value)
                            except (ValueError, TypeError):
                                pass
            else:
                # Fallback defaults if settings table does not exist yet
                self._enabled = True
                self._max_req = 60
        except Exception:
            # Fallback defaults if settings table does not exist yet
            self._enabled = True
            self._max_req = 60
        self._loaded = True

    def reset_cache(self) -> None:
        """Force a fresh load from DB on next request (call after setting update)."""
        self._loaded = False
        self._windows.clear()

    async def is_allowed(self, key: str, request: Request | None = None) -> tuple[bool, int]:
        """Check rate limit for *key*. Returns (allowed, remaining)."""
        await self._load_config(request)
        if self._enabled is False:
            return True, self._max_req
        # Ensure the window exists with the CURRENT configured max_requests.
        # defaultdict would create it with the class default (60), ignoring
        # the DB-configured value — so we create/update explicitly.
        window = self._windows.get(key)
        if window is None:
            window = _SlidingWindow(max_requests=self._max_req, window_sec=self._window_sec)
            self._windows[key] = window
        else:
            # Keep the window's limit in sync with the configured value
            # (e.g. after an admin changes the setting via reset_cache)
            window._max_requests = self._max_req
            window._window_sec = self._window_sec
        allowed = window.allow()
        return allowed, window.remaining


# Singleton — shared across workers only when deployed single-process
_limiter = _MemoryRateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply rate limiting to configured paths (auth endpoints by default).

    Reads ``rate_limit_enabled`` and ``api_rate_limit_per_minute`` from
    ``PlatformSetting`` so rates are configurable through the Settings admin UI.
    """

    def __init__(
        self,
        app,
        paths: list[str] | None = None,
    ) -> None:
        super().__init__(app)
        self.paths = paths or ["/api/v1/auth/login", "/api/v1/auth/register"]

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        # Only rate-limit the configured paths
        if not any(path.startswith(p) or path == p for p in self.paths):
            return await call_next(request)

        # Use client IP (or forwarded-for header) as key
        ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "unknown")

        allowed, remaining = await _limiter.is_allowed(ip, request)

        response: Response
        if allowed:
            response = await call_next(request)
        else:
            response = JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Try again later."},
            )

        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(time.time()) + 60)
        return response


def reset_rate_limiter_cache() -> None:
    """Public helper: call after updating rate limit settings via the admin UI."""
    _limiter.reset_cache()
    _limiter._windows.clear()
