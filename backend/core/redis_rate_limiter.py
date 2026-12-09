"""Redis-backed tenant-scoped rate limiter.

Provides distributed rate limiting with tenant isolation for multi-tenant deployments.
Uses sliding window algorithm with Redis sorted sets for precise rate limiting.
Supports adaptive rate limiting with burst handling.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum

import redis.asyncio as redis
from core.config import settings
from redis.asyncio.connection import ConnectionPool

logger = logging.getLogger(__name__)


class RateLimitAlgorithm(Enum):
    """Rate limiting algorithm."""
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    FIXED_WINDOW = "fixed_window"
    ADAPTIVE = "adaptive"  # Combines sliding window with burst allowance


@dataclass
class RateLimitConfig:
    """Configuration for a rate limit rule."""
    max_requests: int
    window_seconds: int
    scope: str  # "tenant", "user", "ip", "global"
    algorithm: RateLimitAlgorithm = RateLimitAlgorithm.SLIDING_WINDOW
    # Sensitive paths (pre-auth) fail CLOSED on a rate-limiter outage:
    # brute-force protection must not silently disappear when Redis is down.
    # Fail open for everything else so an observability dependency never
    # takes the whole API down.
    sensitive: bool = False
    # Adaptive/burst settings
    burst_allowance: int = 0  # Extra requests allowed in burst
    burst_window_seconds: int = 10  # Short window for burst detection
    # Tier-based multipliers (e.g., premium users get higher limits)
    tier_multipliers: dict[str, float] = field(default_factory=dict)


class RedisRateLimiter:
    """Redis-backed distributed rate limiter with tenant isolation.

    Features:
    - Tenant-scoped rate limits (each tenant has independent limits)
    - User-scoped limits within tenant
    - IP-based limits as fallback
    - Configurable via settings table
    - Sliding window algorithm using Redis sorted sets
    - Token bucket for burst handling
    - Adaptive rate limiting (tier-aware with burst allowance)
    - Automatic cleanup of expired entries
    """

    def __init__(
        self,
        redis_url: str | None = None,
        default_config: RateLimitConfig | None = None,
        fail_closed_on_outage: bool | None = None,
    ) -> None:
        self.redis_url = redis_url or settings.redis_url
        self.default_config = default_config or RateLimitConfig(
            max_requests=60,
            window_seconds=60,
            scope="tenant",
        )
        # Fail closed on Redis outage by default: brute-force protection on
        # pre-auth routes must never silently disappear. Set to False only
        # in environments where availability outweighs the risk.
        self.fail_closed_on_outage = (
            settings.rate_limiter_fail_closed_on_outage
            if fail_closed_on_outage is None
            else fail_closed_on_outage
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

    def _build_key(self, identifier: str, scope: str, tenant_id: int | None = None, suffix: str = "") -> str:
        """Build Redis key with tenant isolation."""
        parts = ["ratelimit", scope]
        if tenant_id is not None:
            parts.append(f"tenant:{tenant_id}")
        parts.append(identifier)
        if suffix:
            parts.append(suffix)
        return ":".join(parts)

    def _get_effective_limit(self, config: RateLimitConfig, tier: str | None = None) -> int:
        """Calculate effective limit based on tier multiplier."""
        base_limit = config.max_requests
        if tier and tier in config.tier_multipliers:
            return int(base_limit * config.tier_multipliers[tier])
        return base_limit

    async def is_allowed(
        self,
        identifier: str,
        tenant_id: int | None = None,
        user_id: int | None = None,
        config: RateLimitConfig | None = None,
        tier: str | None = None,
    ) -> tuple[bool, int, int]:
        """Check if request is allowed under rate limit.

        Args:
            identifier: Unique identifier (IP, user ID, API key, etc.)
            tenant_id: Tenant ID for isolation (required for tenant scope)
            user_id: User ID for user-scoped limits
            config: Optional custom config, uses default if not provided
            tier: User tier for tier-based limits (e.g., "free", "pro", "enterprise")

        Returns:
            Tuple of (allowed, remaining_requests, reset_timestamp)
        """
        cfg = config or self.default_config
        now = time.time()
        window_start = now - cfg.window_seconds

        # Apply tier multiplier
        effective_limit = self._get_effective_limit(cfg, tier)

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

        # Degrade gracefully when Redis is unreachable: fail CLOSED on
        # sensitive pre-auth paths (brute-force protection must not silently
        # disappear) when the operator enabled fail-closed mode, and fail
        # OPEN elsewhere so an observability dependency never takes the
        # whole API down.
        try:
            client = await self._get_client()
            await client.ping()
        except Exception:
            # Production keeps fail_closed_on_outage=true, so sensitive
            # (pre-auth) paths fail closed and everything else fails open.
            # The test rig disables the toggle (no Redis server).
            if self.fail_closed_on_outage and cfg.sensitive:
                raise
            logger.warning(
                "Redis unavailable for rate limiting; allowing request "
                "(scope=%s, key=%s)", cfg.scope, key,
            )
            return True, cfg.max_requests, int(time.time()) + cfg.window_seconds

        # Choose algorithm
        if cfg.algorithm == RateLimitAlgorithm.TOKEN_BUCKET:
            return await self._token_bucket_check(client, key, cfg, effective_limit, now)
        elif cfg.algorithm == RateLimitAlgorithm.ADAPTIVE:
            return await self._adaptive_check(client, key, cfg, effective_limit, now, tenant_id, identifier)
        elif cfg.algorithm == RateLimitAlgorithm.FIXED_WINDOW:
            return await self._fixed_window_check(client, key, cfg, effective_limit, now)
        else:  # SLIDING_WINDOW
            return await self._sliding_window_check(client, key, cfg, effective_limit, now, window_start)

    async def _sliding_window_check(
        self,
        client: redis.Redis,
        key: str,
        config: RateLimitConfig,
        effective_limit: int,
        now: float,
        window_start: float,
    ) -> tuple[bool, int, int]:
        """Sliding window algorithm using sorted sets."""
        pipe = client.pipeline()

        # Remove expired entries
        pipe.zremrangebyscore(key, 0, window_start)

        # Count current requests in window
        pipe.zcard(key)

        # Get current count
        results = await pipe.execute()
        current_count = results[1]

        allowed = current_count < effective_limit
        remaining = max(0, effective_limit - current_count)

        if allowed:
            # Add current request with timestamp as both member and score
            await client.zadd(key, {str(now): now})
            # Set expiry on key to auto-cleanup
            await client.expire(key, config.window_seconds + 1)

        reset_time = int(now) + config.window_seconds
        return allowed, remaining, reset_time

    async def _fixed_window_check(
        self,
        client: redis.Redis,
        key: str,
        config: RateLimitConfig,
        effective_limit: int,
        now: float,
    ) -> tuple[bool, int, int]:
        """Fixed window algorithm using simple counter."""
        window_key = f"{key}:{int(now // config.window_seconds)}"
        current = await client.incr(window_key)
        if current == 1:
            await client.expire(window_key, config.window_seconds + 1)

        allowed = current <= effective_limit
        remaining = max(0, effective_limit - current)
        reset_time = int((now // config.window_seconds) + 1) * config.window_seconds
        return allowed, remaining, reset_time

    async def _token_bucket_check(
        self,
        client: redis.Redis,
        key: str,
        config: RateLimitConfig,
        effective_limit: int,
        now: float,
    ) -> tuple[bool, int, int]:
        """Token bucket algorithm for burst handling."""
        bucket_key = f"{key}:bucket"
        # Tokens regenerate at rate: max_requests / window_seconds per second
        rate = config.max_requests / config.window_seconds

        # Get current state
        pipe = client.pipeline()
        pipe.hmget(bucket_key, "tokens", "last_update")
        results = await pipe.execute()
        tokens_data = results[0]

        if tokens_data[0] is None:
            # New bucket - start full
            tokens = float(effective_limit)
            last_update = now
        else:
            tokens = float(tokens_data[0])
            last_update = float(tokens_data[1]) if tokens_data[1] else now

        # Add tokens based on time elapsed
        elapsed = now - last_update
        tokens = min(effective_limit, tokens + elapsed * rate)

        allowed = tokens >= 1
        if allowed:
            tokens -= 1

        # Save state
        await client.hmset(bucket_key, {"tokens": tokens, "last_update": now})
        await client.expire(bucket_key, config.window_seconds * 2)

        remaining = int(tokens)
        reset_time = int(now + (1 - tokens) / rate) if tokens < 1 else int(now + config.window_seconds)
        return allowed, remaining, reset_time

    async def _adaptive_check(
        self,
        client: redis.Redis,
        key: str,
        config: RateLimitConfig,
        effective_limit: int,
        now: float,
        tenant_id: int | None,
        identifier: str,
    ) -> tuple[bool, int, int]:
        """Adaptive rate limiting: sliding window + burst allowance + burst detection.

        Allows bursts up to burst_allowance within burst_window_seconds,
        but applies stricter limits if sustained high rate is detected.
        """
        # First check sliding window for sustained rate
        window_start = now - config.window_seconds
        pipe = client.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zcard(key)
        results = await pipe.execute()
        sustained_count = results[1]

        # Check burst window
        burst_window_start = now - config.burst_window_seconds
        burst_key = self._build_key(identifier, config.scope, tenant_id, "burst")
        pipe = client.pipeline()
        pipe.zremrangebyscore(burst_key, 0, burst_window_start)
        pipe.zcard(burst_key)
        results = await pipe.execute()
        burst_count = results[1]

        # Adaptive logic: allow burst if not sustained high rate
        if burst_count < config.burst_allowance:
            # Allow burst
            await client.zadd(burst_key, {str(now): now})
            await client.expire(burst_key, config.burst_window_seconds + 1)

            # Also track in main window
            await client.zadd(key, {str(now): now})
            await client.expire(key, config.window_seconds + 1)

            remaining = effective_limit - sustained_count + config.burst_allowance - burst_count - 1
            return True, max(0, remaining), int(now + config.window_seconds)

        # If burst exceeded, check sustained rate
        if sustained_count < effective_limit:
            # Allow normal request
            await client.zadd(key, {str(now): now})
            await client.expire(key, config.window_seconds + 1)
            remaining = effective_limit - sustained_count - 1
            return True, max(0, remaining), int(now + config.window_seconds)

        # Both burst and sustained exceeded
        remaining = 0
        reset_time = int(now + config.window_seconds)
        return False, remaining, reset_time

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
        # Also delete burst key
        burst_key = f"{key}:burst"
        await client.delete(burst_key)
        # Also delete bucket key
        bucket_key = f"{key}:bucket"
        await client.delete(bucket_key)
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
