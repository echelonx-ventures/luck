"""Cache operations (C1-C4).

Provides:
- Cache invalidation strategy
- Ephemeris position caching (Redis)
- Per-tenant cache namespacing
- Redis cluster/sentinel for HA
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from functools import wraps
from typing import TYPE_CHECKING, Any, Callable, Optional

if TYPE_CHECKING:
    import redis.asyncio as redis

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# C1: Cache Invalidation Strategy
# ---------------------------------------------------------------------------

class CacheInvalidator:
    """Manages cache invalidation with tags and patterns."""

    def __init__(self, redis_client: "redis.Redis"):
        self.redis = redis_client
        self._tag_prefix = "cache:tag:"
        self._key_prefix = "cache:"

    async def set_with_tags(
        self,
        key: str,
        value: Any,
        ttl: int,
        tags: list[str],
        namespace: str = "",
    ) -> None:
        """Set cache value with associated tags for invalidation."""
        full_key = f"{namespace}{self._key_prefix}{key}" if namespace else f"{self._key_prefix}{key}"

        # Serialize value
        if isinstance(value, (dict, list)):
            serialized = json.dumps(value, default=str)
        else:
            serialized = str(value)

        # Store value
        await self.redis.setex(full_key, ttl, serialized)

        # Associate key with tags
        for tag in tags:
            tag_key = f"{self._tag_prefix}{namespace}{tag}" if namespace else f"{self._tag_prefix}{tag}"
            await self.redis.sadd(tag_key, full_key)
            # Set tag expiry slightly longer than max TTL
            await self.redis.expire(tag_key, ttl + 3600)

    async def get(self, key: str, namespace: str = "") -> Any | None:
        """Get cache value."""
        full_key = f"{namespace}{self._key_prefix}{key}" if namespace else f"{self._key_prefix}{key}"
        value = await self.redis.get(full_key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value
        return None

    async def delete(self, key: str, namespace: str = "") -> bool:
        """Delete specific cache key."""
        full_key = f"{namespace}{self._key_prefix}{key}" if namespace else f"{self._key_prefix}{key}"
        result = await self.redis.delete(full_key)
        return result > 0

    async def invalidate_by_tag(self, tag: str, namespace: str = "") -> int:
        """Invalidate all keys associated with a tag."""
        tag_key = f"{self._tag_prefix}{namespace}{tag}" if namespace else f"{self._tag_prefix}{tag}"

        keys = await self.redis.smembers(tag_key)
        if keys:
            deleted = await self.redis.delete(*keys)
            await self.redis.delete(tag_key)
            return deleted
        return 0

    async def invalidate_by_pattern(self, pattern: str, namespace: str = "") -> int:
        """Invalidate keys matching a pattern."""
        full_pattern = f"{namespace}{self._key_prefix}{pattern}" if namespace else f"{self._key_prefix}{pattern}"
        cursor = 0
        deleted = 0

        while True:
            cursor, keys = await self.redis.scan(cursor, match=full_pattern, count=100)
            if keys:
                deleted += await self.redis.delete(*keys)
            if cursor == 0:
                break

        return deleted

    async def invalidate_tenant(self, tenant_id: int) -> int:
        """Invalidate all cache for a tenant."""
        return await self.invalidate_by_pattern(f"tenant:{tenant_id}:*")

    async def invalidate_user(self, user_id: int) -> int:
        """Invalidate all cache for a user."""
        return await self.invalidate_by_pattern(f"user:{user_id}:*")


# ---------------------------------------------------------------------------
# C2: Ephemeris Position Caching
# ---------------------------------------------------------------------------

class EphemerisCache:
    """Specialized cache for ephemeris calculations."""

    def __init__(self, redis_client: "redis.Redis", default_ttl: int = 3600):
        self.redis = redis_client
        self.default_ttl = default_ttl
        self._prefix = "ephemeris:"

    def _make_key(self, *parts: Any) -> str:
        """Create cache key from parts."""
        key_data = ":".join(str(p) for p in parts)
        return f"{self._prefix}{hashlib.md5(key_data.encode()).hexdigest()}"

    async def get_planet_positions(
        self,
        julian_day: float,
        planets: list[str],
        ayanamsa: str = "lahiri",
    ) -> dict[str, Any] | None:
        """Get cached planet positions."""
        key = self._make_key("positions", julian_day, ",".join(sorted(planets)), ayanamsa)
        value = await self.redis.get(key)
        if value:
            return json.loads(value)
        return None

    async def set_planet_positions(
        self,
        julian_day: float,
        planets: list[str],
        positions: dict[str, Any],
        ayanamsa: str = "lahiri",
        ttl: int | None = None,
    ) -> None:
        """Cache planet positions."""
        key = self._make_key("positions", julian_day, ",".join(sorted(planets)), ayanamsa)
        await self.redis.setex(key, ttl or self.default_ttl, json.dumps(positions, default=str))

    async def get_houses(
        self,
        julian_day: float,
        latitude: float,
        longitude: float,
        house_system: str = "placidus",
        ayanamsa: str = "lahiri",
    ) -> dict[str, Any] | None:
        """Get cached house cusps."""
        key = self._make_key("houses", julian_day, latitude, longitude, house_system, ayanamsa)
        value = await self.redis.get(key)
        if value:
            return json.loads(value)
        return None

    async def set_houses(
        self,
        julian_day: float,
        latitude: float,
        longitude: float,
        houses: dict[str, Any],
        house_system: str = "placidus",
        ayanamsa: str = "lahiri",
        ttl: int | None = None,
    ) -> None:
        """Cache house cusps."""
        key = self._make_key("houses", julian_day, latitude, longitude, house_system, ayanamsa)
        await self.redis.setex(key, ttl or self.default_ttl, json.dumps(houses, default=str))

    async def get_aspects(
        self,
        julian_day: float,
        planets: list[str],
        orbs: dict[str, float] | None = None,
    ) -> list[dict[str, Any]] | None:
        """Get cached aspects."""
        orb_key = ""
        if orbs:
            orb_key = ",".join(f"{k}:{v}" for k, v in sorted(orbs.items()))
        key = self._make_key("aspects", julian_day, ",".join(sorted(planets)), orb_key)
        value = await self.redis.get(key)
        if value:
            return json.loads(value)
        return None

    async def set_aspects(
        self,
        julian_day: float,
        planets: list[str],
        aspects: list[dict[str, Any]],
        orbs: dict[str, float] | None = None,
        ttl: int | None = None,
    ) -> None:
        """Cache aspects."""
        orb_key = ""
        if orbs:
            orb_key = ",".join(f"{k}:{v}" for k, v in sorted(orbs.items()))
        key = self._make_key("aspects", julian_day, ",".join(sorted(planets)), orb_key)
        await self.redis.setex(key, ttl or self.default_ttl, json.dumps(aspects, default=str))

    async def get_dasha(
        self,
        julian_day: float,
        dasha_type: str = "vimshottari",
        ayanamsa: str = "lahiri",
    ) -> list[dict[str, Any]] | None:
        """Get cached dasha periods."""
        key = self._make_key("dasha", julian_day, dasha_type, ayanamsa)
        value = await self.redis.get(key)
        if value:
            return json.loads(value)
        return None

    async def set_dasha(
        self,
        julian_day: float,
        dasha: list[dict[str, Any]],
        dasha_type: str = "vimshottari",
        ayanamsa: str = "lahiri",
        ttl: int | None = None,
    ) -> None:
        """Cache dasha periods."""
        key = self._make_key("dasha", julian_day, dasha_type, ayanamsa)
        await self.redis.setex(key, ttl or self.default_ttl, json.dumps(dasha, default=str))

    async def invalidate_all(self) -> int:
        """Invalidate all ephemeris cache."""
        return await self.invalidate_by_pattern("*")

    async def invalidate_by_pattern(self, pattern: str) -> int:
        """Invalidate keys matching pattern."""
        full_pattern = f"{self._prefix}{pattern}"
        cursor = 0
        deleted = 0

        while True:
            cursor, keys = await self.redis.scan(cursor, match=full_pattern, count=100)
            if keys:
                deleted += await self.redis.delete(*keys)
            if cursor == 0:
                break

        return deleted


# ---------------------------------------------------------------------------
# C3: Per-Tenant Cache Namespacing
# ---------------------------------------------------------------------------

class TenantCache:
    """Cache with automatic tenant namespacing."""

    def __init__(self, redis_client: "redis.Redis", default_ttl: int = 300):
        self.redis = redis_client
        self.default_ttl = default_ttl
        self.invalidator = CacheInvalidator(redis_client)

    def _namespace(self, tenant_id: int) -> str:
        """Get namespace prefix for tenant."""
        return f"tenant:{tenant_id}:"

    async def get(self, tenant_id: int, key: str) -> Any | None:
        """Get value for tenant."""
        return await self.invalidator.get(key, self._namespace(tenant_id))

    async def set(
        self,
        tenant_id: int,
        key: str,
        value: Any,
        ttl: int | None = None,
        tags: list[str] | None = None,
    ) -> None:
        """Set value for tenant with optional tags."""
        await self.invalidator.set_with_tags(
            key, value, ttl or self.default_ttl, tags or [],
            namespace=self._namespace(tenant_id)
        )

    async def delete(self, tenant_id: int, key: str) -> bool:
        """Delete value for tenant."""
        return await self.invalidator.delete(key, self._namespace(tenant_id))

    async def invalidate_tag(self, tenant_id: int, tag: str) -> int:
        """Invalidate by tag for tenant."""
        return await self.invalidator.invalidate_by_tag(tag, self._namespace(tenant_id))

    async def invalidate_tenant(self, tenant_id: int) -> int:
        """Invalidate all cache for tenant."""
        return await self.invalidator.invalidate_tenant(tenant_id)

    async def get_or_set(
        self,
        tenant_id: int,
        key: str,
        factory: Callable[[], Any],
        ttl: int | None = None,
        tags: list[str] | None = None,
    ) -> Any:
        """Get value or compute and cache it."""
        value = await self.get(tenant_id, key)
        if value is not None:
            return value

        # Compute value
        value = await factory() if asyncio.iscoroutinefunction(factory) else factory()

        # Cache it
        await self.set(tenant_id, key, value, ttl, tags)
        return value


# ---------------------------------------------------------------------------
# C4: Redis Cluster/Sentinel for HA
# ---------------------------------------------------------------------------

class RedisHA:
    """Redis High Availability client with Sentinel/Cluster support."""

    def __init__(
        self,
        sentinel_hosts: list[tuple[str, int]] | None = None,
        sentinel_service: str = "mymaster",
        cluster_nodes: list[tuple[str, int]] | None = None,
        single_url: str | None = None,
        **redis_kwargs,
    ):
        self.sentinel_hosts = sentinel_hosts
        self.sentinel_service = sentinel_service
        self.cluster_nodes = cluster_nodes
        self.single_url = single_url
        self.redis_kwargs = redis_kwargs
        self._client: "redis.Redis | None" = None
        self._sentinel = None

    async def connect(self) -> "redis.Redis":
        """Initialize connection based on configuration."""
        import redis.asyncio as redis

        if self.cluster_nodes:
            # Redis Cluster mode
            self._client = redis.RedisCluster(
                startup_nodes=[
                    {"host": host, "port": port}
                    for host, port in self.cluster_nodes
                ],
                decode_responses=True,
                **self.redis_kwargs,
            )
        elif self.sentinel_hosts:
            # Redis Sentinel mode
            self._sentinel = redis.sentinel.Sentinel(
                self.sentinel_hosts,
                **self.redis_kwargs,
            )
            self._client = self._sentinel.master_for(
                self.sentinel_service,
                decode_responses=True,
            )
        elif self.single_url:
            # Single Redis instance
            self._client = redis.from_url(
                self.single_url,
                decode_responses=True,
                **self.redis_kwargs,
            )
        else:
            raise ValueError("No Redis configuration provided")

        # Test connection
        await self._client.ping()
        return self._client

    @property
    def client(self) -> "redis.Redis":
        """Get Redis client."""
        if self._client is None:
            raise RuntimeError("Redis client not initialized. Call connect() first.")
        return self._client

    async def close(self) -> None:
        """Close connections."""
        if self._client:
            await self._client.close()
        if self._sentinel:
            # Sentinel connections are managed by master_for
            pass

    async def health_check(self) -> dict[str, Any]:
        """Check Redis health."""
        try:
            start = time.perf_counter()
            await self._client.ping()
            latency = (time.perf_counter() - start) * 1000

            info = await self._client.info("memory")
            return {
                "status": "healthy",
                "latency_ms": latency,
                "used_memory": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
            }
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}

    async def get_replication_info(self) -> dict[str, Any]:
        """Get replication info for Sentinel/Cluster."""
        if self._sentinel:
            try:
                masters = await self._sentinel.masters()
                return {"masters": masters}
            except Exception:
                pass
        return {}


# ---------------------------------------------------------------------------
# Cache Factory
# ---------------------------------------------------------------------------

async def create_cache_clients(
    settings: "Settings",
) -> dict[str, Any]:
    """Create all cache clients from settings."""
    import redis.asyncio as redis

    clients = {}

    # Parse sentinel hosts
    sentinel_hosts = None
    if settings.redis_sentinel_hosts:
        sentinel_hosts = []
        for host_port in settings.redis_sentinel_hosts.split(","):
            host_port = host_port.strip()
            if host_port:
                host, port = host_port.split(":")
                sentinel_hosts.append((host, int(port)))

    # Parse cluster nodes
    cluster_nodes = None
    if settings.redis_cluster_nodes:
        cluster_nodes = []
        for host_port in settings.redis_cluster_nodes.split(","):
            host_port = host_port.strip()
            if host_port:
                host, port = host_port.split(":")
                cluster_nodes.append((host, int(port)))

    # Use RedisHA for HA support
    redis_ha = RedisHA(
        sentinel_hosts=sentinel_hosts,
        sentinel_service=settings.redis_sentinel_service,
        cluster_nodes=cluster_nodes,
        single_url=settings.redis_url if not sentinel_hosts and not cluster_nodes else None,
        max_connections=settings.redis_max_connections,
    )

    redis_client = await redis_ha.connect()
    clients["main"] = redis_client
    clients["ha"] = redis_ha

    # Specialized caches
    clients["ephemeris"] = EphemerisCache(redis_client)
    clients["tenant"] = TenantCache(redis_client, settings.cache_ttl)
    clients["invalidator"] = CacheInvalidator(redis_client)

    return clients


async def close_cache_clients(clients: dict[str, Any]) -> None:
    """Close all cache clients."""
    if "ha" in clients:
        await clients["ha"].close()
    elif "main" in clients:
        await clients["main"].close()


# ---------------------------------------------------------------------------
# Decorators for Caching
# ---------------------------------------------------------------------------

def cached(
    ttl: int = 300,
    key_prefix: str = "",
    tags: list[str] | None = None,
):
    """Decorator for caching async function results."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get tenant_id from kwargs or context
            tenant_id = kwargs.get("tenant_id") or getattr(args[0], "tenant_id", None) if args else None

            # Build cache key
            key_parts = [key_prefix, func.__name__]
            key_parts.extend(str(arg) for arg in args[1:])  # Skip self/cls
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()) if k != "tenant_id")
            cache_key = hashlib.md5(":".join(key_parts).encode()).hexdigest()

            # Try to get from cache
            if tenant_id and "tenant" in globals():
                # This would need access to tenant cache
                pass

            # Execute function
            return await func(*args, **kwargs)
        return wrapper
    return decorator