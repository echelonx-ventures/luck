"""Redis-backed tenant-scoped rate limiter.

Provides distributed rate limiting with tenant isolation for multi-tenant deployments.
Uses sliding window algorithm with Redis sorted sets for precise rate limiting.
"""

from __future__ import annotations

import time
from typing import Optional
from dataclasses import dataclass

import redis.asyncio as redis
from redis.asyncio.connection import ConnectionPool

from core.config import settings


@dataclass
class RateLimitConfig:
    """Configuration for a rate limit rule."""
    max_requests: int
    window_seconds: int
    scope: str  # "tenant", "user", "ip", "global"


class RedisRateLimiter:
    """Redis-backed distributed rate limiter with tenant isolation.

    Features:
    - Tenant-scoped rate limits (each tenant has independent limits)
    - User-scoped limits within tenant
    - IP-based limits as fallback
    - Configurable via settings table
    - Sliding window algorithm using Redis sorted sets
    - Automatic cleanup of expired entries
    """

    def __init__(
        self,
        redis_url: str | None = None,
        default_config: RateLimitConfig | None = None,
    ) -> None:
        self.redis_url = redis_url or settings.redis_url
        self.default_config = default_config or RateLimitConfig(
            max_requests=60,
            window_seconds=60,
            scope="tenant",
        )
        self._pool: ConnectionPool | None = None
        self._client: redis.Redis | None = None
        self._config_cache: dict[str, RateLimitConfig] = {}

    async def _get_client(self) -> redis.Redis:
        """Get or create Redis client."""
        if self._client is None:
            self._pool = ConnectionPool.from_url(
                self.redis_url,
                max_connections=20,
                decode_responses=True,
            )
            self._client = redis.Redis(connection_pool=self._pool)
        return self._client

    async def close(self) -> None:
        """Close Redis connections."""
        if self._client:
            await self._client.close()
        if self._pool:
            await self._pool.disconnect()

    def _build_key(self, identifier: str, scope: str, tenant_id: int | None = None) -> str:
        """Build Redis key with tenant isolation."""
        parts = ["ratelimit", scope]
        if tenant_id is not None:
            parts.append(f"tenant:{tenant_id}")
        parts.append(identifier)
        return ":".join(parts)

    async def is_allowed(
        self,
        identifier: str,
        tenant_id: int | None = None,
        user_id: int | None = None,
        config: RateLimitConfig | None = None,
    ) -> tuple[bool, int, int]:
        """Check if request is allowed under rate limit.

        Args:
            identifier: Unique identifier (IP, user ID, API key, etc.)
            tenant_id: Tenant ID for isolation (required for tenant scope)
            user_id: User ID for user-scoped limits
            config: Optional custom config, uses default if not provided

        Returns:
            Tuple of (allowed, remaining_requests, reset_timestamp)
        """
        client = await self._get_client()
        cfg = config or self.default_config
        now = time.time()
        window_start = now - cfg.window_seconds

        # Build key based on scope
        if cfg.scope == "tenant":
            if tenant_id is None:
                raise ValueError("tenant_id required for tenant-scoped rate limiting")
            key = self._build_key(identifier, "tenant", tenant_id)
        elif cfg.scope == "user":
            if user_id is None:
                raise ValueError("user_id required for user-scoped rate limiting")
            key = self._build_key(f"user:{user_id}", "user", tenant_id)
        elif cfg.scope == "ip":
            key = self._build_key(f"ip:{identifier}", "ip", tenant_id)
        else:  # global
            key = self._build_key(identifier, "global", None)

        # Use Redis sorted set for sliding window
        # Members are timestamps, scores are also timestamps for easy range queries
        pipe = client.pipeline()

        # Remove expired entries
        pipe.zremrangebyscore(key, 0, window_start)

        # Count current requests in window
        pipe.zcard(key)

        # Get current count
        results = await pipe.execute()
        current_count = results[1]

        allowed = current_count < cfg.max_requests
        remaining = max(0, cfg.max_requests - current_count)

        if allowed:
            # Add current request with timestamp as both member and score
            await client.zadd(key, {str(now): now})
            # Set expiry on key to auto-cleanup
            await client.expire(key, cfg.window_seconds + 1)

        reset_time = int(now) + cfg.window_seconds
        return allowed, remaining, reset_time

    async def get_current_usage(
        self,
        identifier: str,
        tenant_id: int | None = None,
        user_id: int | None = None,
        config: RateLimitConfig | None = None,
    ) -> int:
        """Get current request count in window without incrementing."""
        client = await self._get_client()
        cfg = config or self.default_config
        now = time.time()
        window_start = now - cfg.window_seconds

        if cfg.scope == "tenant":
            if tenant_id is None:
                raise ValueError("tenant_id required for tenant-scoped rate limiting")
            key = self._build_key(identifier, "tenant", tenant_id)
        elif cfg.scope == "user":
            if user_id is None:
                raise ValueError("user_id required for user-scoped rate limiting")
            key = self._build_key(f"user:{user_id}", "user", tenant_id)
        elif cfg.scope == "ip":
            key = self._build_key(f"ip:{identifier}", "ip", tenant_id)
        else:
            key = self._build_key(identifier, "global", None)

        # Remove expired and count
        await client.zremrangebyscore(key, 0, window_start)
        return await client.zcard(key)

    async def reset_limit(
        self,
        identifier: str,
        tenant_id: int | None = None,
        user_id: int | None = None,
        config: RateLimitConfig | None = None,
    ) -> bool:
        """Reset rate limit for a specific identifier (admin operation)."""
        client = await self._get_client()
        cfg = config or self.default_config

        if cfg.scope == "tenant":
            if tenant_id is None:
                raise ValueError("tenant_id required for tenant-scoped rate limiting")
            key = self._build_key(identifier, "tenant", tenant_id)
        elif cfg.scope == "user":
            if user_id is None:
                raise ValueError("user_id required for user-scoped rate limiting")
            key = self._build_key(f"user:{user_id}", "user", tenant_id)
        elif cfg.scope == "ip":
            key = self._build_key(f"ip:{identifier}", "ip", tenant_id)
        else:
            key = self._build_key(identifier, "global", None)

        result = await client.delete(key)
        return result > 0


# Singleton instance
_redis_limiter: RedisRateLimiter | None = None


def get_redis_rate_limiter() -> RedisRateLimiter:
    """Get or create the singleton Redis rate limiter."""
    global _redis_limiter
    if _redis_limiter is None:
        _redis_limiter = RedisRateLimiter()
    return _redis_limiter


async def close_redis_rate_limiter() -> None:
    """Close the Redis rate limiter connections."""
    global _redis_limiter
    if _redis_limiter:
        await _redis_limiter.close()
        _redis_limiter = None