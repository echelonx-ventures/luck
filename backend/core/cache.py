"""Async Redis cache layer with TTL support.

Reads connection parameters from :class:`~core.config.Settings`.
"""

import hashlib
import json
import logging
from typing import Any, Optional

from redis.asyncio import Redis

from .config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cache class
# ---------------------------------------------------------------------------


class Cache:
    """Lightweight async Redis cache with JSON serialisation and TTL."""

    def __init__(self, redis: Optional[Redis] = None) -> None:
        self._redis: Optional[Redis] = redis
        self._connected: bool = redis is not None

    # -- connection ---------------------------------------------------------

    def connect(self, url: Optional[str] = None) -> None:
        """Connect to Redis.

        Uses ``url`` if given, otherwise falls back to
        ``settings.redis_url`` from the application configuration.
        """
        if self._connected:
            return
        source = url or settings.redis_url
        self._redis = Redis.from_url(source, decode_responses=True)
        self._connected = True

    async def close(self) -> None:
        """Close the underlying Redis connection."""
        if self._redis is not None:
            await self._redis.aclose()
            self._connected = False

    # -- CRUD ---------------------------------------------------------------

    async def get(self, key: str) -> Optional[Any]:
        """Fetch a value by key, returning ``None`` on miss or error."""
        if not self._connected or self._redis is None:
            return None
        try:
            data = await self._redis.get(key)
            if data:
                return json.loads(data)
        except Exception as exc:  # pragma: no cover – infra issue
            logger.warning("Cache get failed for key %r: %s", key, exc)
        return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Store *value* under *key* with a TTL (default from settings)."""
        if not self._connected or self._redis is None:
            return
        if ttl is None:
            ttl = settings.cache_ttl
        try:
            await self._redis.setex(key, ttl, json.dumps(value))
        except Exception as exc:  # pragma: no cover – infra issue
            logger.warning("Cache set failed for key %r: %s", key, exc)

    async def delete(self, key: str) -> None:
        """Remove a key from the cache."""
        if not self._connected or self._redis is None:
            return
        try:
            await self._redis.delete(key)
        except Exception as exc:  # pragma: no cover – infra issue
            logger.warning("Cache delete failed for key %r: %s", key, exc)

    # -- key helpers --------------------------------------------------------

    def make_key(self, prefix: str, *parts: str) -> str:
        """Build a cache key as ``prefix:part1:part2…``."""
        return ":".join([prefix] + list(parts))

    @staticmethod
    def hash_key(*parts: str) -> str:
        """Return a short SHA-256 digest of the joined parts (16 hex chars)."""
        return hashlib.sha256(":".join(parts).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

cache = Cache()
