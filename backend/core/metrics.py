"""Prometheus metrics (O3).

Provides:
- HTTP request metrics (latency, count, errors)
- Database query metrics
- Cache hit/miss metrics
- Business metrics (charts created, reports generated, etc.)
- Custom metrics for astrology operations
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from functools import wraps
from typing import TYPE_CHECKING

from core.config import settings

if TYPE_CHECKING:
    from prometheus_client import CollectorRegistry


# Global metrics registry
_registry = None
_metrics_initialized = False


def init_metrics() -> CollectorRegistry | None:
    """Initialize Prometheus metrics."""
    global _registry, _metrics_initialized

    if _metrics_initialized:
        return _registry

    try:
        import os

        from prometheus_client import (
            CollectorRegistry,
            Counter,
            Gauge,
            Histogram,
            Info,
            multiprocess,
        )

        # Use multiprocess registry for gunicorn workers
        if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
            _registry = CollectorRegistry()
            multiprocess.MultiProcessCollector(_registry)
        else:
            _registry = CollectorRegistry()

        # ------------------------------------------------------------------
        # HTTP Metrics
        # ------------------------------------------------------------------
        global http_requests_total, http_request_duration, http_requests_in_progress
        global http_request_size, http_response_size

        http_requests_total = Counter(
            "http_requests_total",
            "Total HTTP requests",
            ["method", "endpoint", "status"],
            registry=_registry,
        )

        http_request_duration = Histogram(
            "http_request_duration_seconds",
            "HTTP request latency in seconds",
            ["method", "endpoint"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
            registry=_registry,
        )

        http_requests_in_progress = Gauge(
            "http_requests_in_progress",
            "HTTP requests currently in progress",
            ["method", "endpoint"],
            registry=_registry,
        )

        http_request_size = Histogram(
            "http_request_size_bytes",
            "HTTP request size in bytes",
            ["method", "endpoint"],
            buckets=(100, 1000, 10000, 100000, 1000000),
            registry=_registry,
        )

        http_response_size = Histogram(
            "http_response_size_bytes",
            "HTTP response size in bytes",
            ["method", "endpoint"],
            buckets=(100, 1000, 10000, 100000, 1000000),
            registry=_registry,
        )

        # ------------------------------------------------------------------
        # Database Metrics
        # ------------------------------------------------------------------
        global db_query_duration, db_query_total, db_pool_size, db_pool_checked_out

        db_query_duration = Histogram(
            "db_query_duration_seconds",
            "Database query latency in seconds",
            ["operation", "table"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
            registry=_registry,
        )

        db_query_total = Counter(
            "db_query_total",
            "Total database queries",
            ["operation", "table", "result"],
            registry=_registry,
        )

        db_pool_size = Gauge(
            "db_pool_size",
            "Database connection pool size",
            registry=_registry,
        )

        db_pool_checked_out = Gauge(
            "db_pool_checked_out",
            "Database connections checked out",
            registry=_registry,
        )

        # ------------------------------------------------------------------
        # Cache Metrics
        # ------------------------------------------------------------------
        global cache_hits_total, cache_misses_total, cache_errors_total, cache_latency

        cache_hits_total = Counter(
            "cache_hits_total",
            "Total cache hits",
            ["cache_type"],
            registry=_registry,
        )

        cache_misses_total = Counter(
            "cache_misses_total",
            "Total cache misses",
            ["cache_type"],
            registry=_registry,
        )

        cache_errors_total = Counter(
            "cache_errors_total",
            "Total cache errors",
            ["cache_type", "error_type"],
            registry=_registry,
        )

        cache_latency = Histogram(
            "cache_latency_seconds",
            "Cache operation latency in seconds",
            ["cache_type", "operation"],
            buckets=(0.0001, 0.0005, 0.001, 0.005, 0.01, 0.05, 0.1),
            registry=_registry,
        )

        # ------------------------------------------------------------------
        # Business Metrics
        # ------------------------------------------------------------------
        global charts_created_total, reports_generated_total, matchmaking_requests_total
        global chat_sessions_total, chat_messages_total, ai_tokens_used_total
        global billing_subscriptions_total, billing_payments_total, billing_invoices_total
        global marketplace_bookings_total, marketplace_reviews_total

        charts_created_total = Counter(
            "charts_created_total",
            "Total birth charts created",
            ["tenant_id", "house_system", "ayanamsa"],
            registry=_registry,
        )

        reports_generated_total = Counter(
            "reports_generated_total",
            "Total reports generated",
            ["tenant_id", "report_type", "language", "status"],
            registry=_registry,
        )

        matchmaking_requests_total = Counter(
            "matchmaking_requests_total",
            "Total matchmaking requests",
            ["tenant_id", "status"],
            registry=_registry,
        )

        chat_sessions_total = Counter(
            "chat_sessions_total",
            "Total chat sessions",
            ["tenant_id", "model", "tier"],
            registry=_registry,
        )

        chat_messages_total = Counter(
            "chat_messages_total",
            "Total chat messages",
            ["tenant_id", "role"],
            registry=_registry,
        )

        ai_tokens_used_total = Counter(
            "ai_tokens_used_total",
            "Total AI tokens used",
            ["tenant_id", "model", "type"],
            registry=_registry,
        )

        billing_subscriptions_total = Counter(
            "billing_subscriptions_total",
            "Total billing subscriptions",
            ["tenant_id", "plan", "status"],
            registry=_registry,
        )

        billing_payments_total = Counter(
            "billing_payments_total",
            "Total billing payments",
            ["tenant_id", "status", "currency"],
            registry=_registry,
        )

        billing_invoices_total = Counter(
            "billing_invoices_total",
            "Total invoices generated",
            ["tenant_id", "status"],
            registry=_registry,
        )

        marketplace_bookings_total = Counter(
            "marketplace_bookings_total",
            "Total marketplace bookings",
            ["tenant_id", "status"],
            registry=_registry,
        )

        marketplace_reviews_total = Counter(
            "marketplace_reviews_total",
            "Total marketplace reviews",
            ["tenant_id", "rating"],
            registry=_registry,
        )

        # ------------------------------------------------------------------
        # Astrology Engine Metrics
        # ------------------------------------------------------------------
        global ephemeris_calculation_duration, dasha_calculation_duration
        global yoga_detection_duration, transit_calculation_duration

        ephemeris_calculation_duration = Histogram(
            "ephemeris_calculation_duration_seconds",
            "Ephemeris calculation latency",
            ["operation"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
            registry=_registry,
        )

        dasha_calculation_duration = Histogram(
            "dasha_calculation_duration_seconds",
            "Dasha calculation latency",
            ["dasha_type"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
            registry=_registry,
        )

        yoga_detection_duration = Histogram(
            "yoga_detection_duration_seconds",
            "Yoga detection latency",
            ["yoga_type"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
            registry=_registry,
        )

        transit_calculation_duration = Histogram(
            "transit_calculation_duration_seconds",
            "Transit calculation latency",
            ["transit_type"],
            buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5),
            registry=_registry,
        )

        # ------------------------------------------------------------------
        # System Info
        # ------------------------------------------------------------------
        global app_info

        app_info = Info(
            "app_info",
            "Application information",
            registry=_registry,
        )
        app_info.info({
            "version": settings.app_version,
            "name": settings.app_name,
        })

        _metrics_initialized = True
        return _registry

    except ImportError:
        return None


def get_registry() -> CollectorRegistry | None:
    """Get the metrics registry."""
    return _registry


# ---------------------------------------------------------------------------
# Metric Helper Functions
# ---------------------------------------------------------------------------

def record_http_request(method: str, endpoint: str, status: int, duration: float) -> None:
    """Record HTTP request metrics."""
    if not _metrics_initialized:
        return
    try:
        http_requests_total.labels(method=method, endpoint=endpoint, status=str(status)).inc()
        http_request_duration.labels(method=method, endpoint=endpoint).observe(duration)
    except Exception:
        pass


def record_db_query(operation: str, table: str, duration: float, success: bool = True) -> None:
    """Record database query metrics."""
    if not _metrics_initialized:
        return
    try:
        db_query_duration.labels(operation=operation, table=table).observe(duration)
        db_query_total.labels(operation=operation, table=table, result="success" if success else "error").inc()
    except Exception:
        pass


def record_cache_hit(cache_type: str) -> None:
    """Record cache hit."""
    if not _metrics_initialized:
        return
    try:
        cache_hits_total.labels(cache_type=cache_type).inc()
    except Exception:
        pass


def record_cache_miss(cache_type: str) -> None:
    """Record cache miss."""
    if not _metrics_initialized:
        return
    try:
        cache_misses_total.labels(cache_type=cache_type).inc()
    except Exception:
        pass


def record_chart_created(tenant_id: int, house_system: str, ayanamsa: str) -> None:
    """Record chart creation."""
    if not _metrics_initialized:
        return
    try:
        charts_created_total.labels(tenant_id=str(tenant_id), house_system=house_system, ayanamsa=ayanamsa).inc()
    except Exception:
        pass


def record_report_generated(tenant_id: int, report_type: str, language: str, status: str) -> None:
    """Record report generation."""
    if not _metrics_initialized:
        return
    try:
        reports_generated_total.labels(tenant_id=str(tenant_id), report_type=report_type, language=language, status=status).inc()
    except Exception:
        pass


def record_booking(tenant_id: int, status: str) -> None:
    """Record marketplace booking."""
    if not _metrics_initialized:
        return
    try:
        marketplace_bookings_total.labels(tenant_id=str(tenant_id), status=status).inc()
    except Exception:
        pass


def record_review(tenant_id: int, rating: int) -> None:
    """Record marketplace review."""
    if not _metrics_initialized:
        return
    try:
        marketplace_reviews_total.labels(tenant_id=str(tenant_id), rating=str(rating)).inc()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Context Managers for Timing
# ---------------------------------------------------------------------------

@asynccontextmanager
async def measure_db_query(operation: str, table: str):
    """Context manager to measure database query duration."""
    start = time.perf_counter()
    success = True
    try:
        yield
    except Exception:
        success = False
        raise
    finally:
        duration = time.perf_counter() - start
        record_db_query(operation, table, duration, success)


@asynccontextmanager
async def measure_ephemeris(operation: str):
    """Context manager to measure ephemeris calculation."""
    if not _metrics_initialized:
        yield
        return

    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        try:
            ephemeris_calculation_duration.labels(operation=operation).observe(duration)
        except Exception:
            pass


@asynccontextmanager
async def measure_dasha(dasha_type: str):
    """Context manager to measure dasha calculation."""
    if not _metrics_initialized:
        yield
        return

    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        try:
            dasha_calculation_duration.labels(dasha_type=dasha_type).observe(duration)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Decorators
# ---------------------------------------------------------------------------

def track_db_query(operation: str, table: str):
    """Decorator to track database query metrics."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            success = True
            try:
                return await func(*args, **kwargs)
            except Exception:
                success = False
                raise
            finally:
                duration = time.perf_counter() - start
                record_db_query(operation, table, duration, success)
        return wrapper
    return decorator


def track_ephemeris(operation: str):
    """Decorator to track ephemeris calculation metrics."""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.perf_counter() - start
                try:
                    ephemeris_calculation_duration.labels(operation=operation).observe(duration)
                except Exception:
                    pass
        return wrapper
    return decorator


# ---------------------------------------------------------------------------
# Metrics Endpoint
# ---------------------------------------------------------------------------

def generate_metrics() -> bytes:
    """Generate Prometheus metrics output."""
    if not _metrics_initialized:
        return b""

    try:
        from prometheus_client import generate_latest
        return generate_latest(_registry)
    except ImportError:
        return b""


def get_content_type() -> str:
    """Get Prometheus content type."""
    try:
        from prometheus_client import CONTENT_TYPE_LATEST
        return CONTENT_TYPE_LATEST
    except ImportError:
        return "text/plain; version=0.0.4; charset=utf-8"
