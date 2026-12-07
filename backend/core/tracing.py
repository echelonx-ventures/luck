"""Request tracing with OpenTelemetry (O2).

Provides:
- OpenTelemetry setup for distributed tracing
- Automatic span creation for HTTP requests
- Database query instrumentation
- Custom span attributes for tenant/user context
- Export to Jaeger, Zipkin, or OTLP
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SpanExporter
    from opentelemetry.trace import Span, Tracer


# Global tracer provider
_tracer_provider: TracerProvider | None = None
_tracer: Tracer | None = None


def init_tracing(
    service_name: str = "luck-platform",
    exporter: SpanExporter | None = None,
    sample_rate: float = 1.0,
) -> None:
    """Initialize OpenTelemetry tracing.

    Args:
        service_name: Name of the service for tracing
        exporter: Span exporter (Jaeger, Zipkin, OTLP, etc.)
        sample_rate: Trace sampling rate (0.0 to 1.0)
    """
    global _tracer_provider, _tracer

    try:
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        from opentelemetry.instrumentation.redis import RedisInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        # OpenTelemetry not installed
        return

    # Create resource
    resource = Resource.create({SERVICE_NAME: service_name})

    # Create tracer provider
    _tracer_provider = TracerProvider(resource=resource)

    # Add span processor with exporter
    if exporter:
        _tracer_provider.add_span_processor(BatchSpanProcessor(exporter))
    else:
        # Default to console exporter for development
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter
        _tracer_provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    # Set global tracer provider
    trace.set_tracer_provider(_tracer_provider)

    # Get tracer
    _tracer = trace.get_tracer(__name__)

    # Instrument libraries
    FastAPIInstrumentor.instrument()
    SQLAlchemyInstrumentor.instrument()
    HTTPXClientInstrumentor.instrument()
    RedisInstrumentor.instrument()
    LoggingInstrumentor.instrument(set_logging_format=True)


def get_tracer() -> Tracer | None:
    """Get the global tracer."""
    return _tracer


def shutdown_tracing() -> None:
    """Shutdown tracer provider."""
    global _tracer_provider
    if _tracer_provider:
        _tracer_provider.shutdown()
        _tracer_provider = None


# ---------------------------------------------------------------------------
# Custom Span Helpers
# ---------------------------------------------------------------------------

def add_tenant_context(span: Span, tenant_id: int | None = None, user_id: int | None = None) -> None:
    """Add tenant/user context to span."""
    if tenant_id is not None:
        span.set_attribute("tenant.id", tenant_id)
    if user_id is not None:
        span.set_attribute("user.id", user_id)


def add_db_context(span: Span, query: str, params: dict | None = None) -> None:
    """Add database context to span."""
    span.set_attribute("db.system", "postgresql")
    span.set_attribute("db.statement", query[:500])  # Truncate long queries
    if params:
        span.set_attribute("db.params", str(params)[:200])


def add_http_context(span: Span, method: str, url: str, status_code: int | None = None) -> None:
    """Add HTTP context to span."""
    span.set_attribute("http.method", method)
    span.set_attribute("http.url", url)
    if status_code:
        span.set_attribute("http.status_code", status_code)


# ---------------------------------------------------------------------------
# Context Manager for Custom Spans
# ---------------------------------------------------------------------------

@asynccontextmanager
async def trace_operation(
    name: str,
    tenant_id: int | None = None,
    user_id: int | None = None,
    attributes: dict | None = None,
):
    """Create a traced operation span.

    Usage:
        async with trace_operation("my_operation", tenant_id=1, user_id=2) as span:
            # Do work
            span.set_attribute("custom.key", "value")
    """
    tracer = get_tracer()
    if not tracer:
        # No tracing initialized, yield a no-op context
        class NoOpSpan:
            def set_attribute(self, *args, **kwargs): pass
            def set_status(self, *args, **kwargs): pass
            def record_exception(self, *args, **kwargs): pass
            def end(self, *args, **kwargs): pass

        yield NoOpSpan()
        return

    with tracer.start_as_current_span(name) as span:
        if tenant_id:
            span.set_attribute("tenant.id", tenant_id)
        if user_id:
            span.set_attribute("user.id", user_id)
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        yield span


# ---------------------------------------------------------------------------
# Exporter Factory
# ---------------------------------------------------------------------------

def create_exporter(exporter_type: str, **kwargs) -> SpanExporter | None:
    """Create a span exporter by type.

    Supported types:
    - "console": Console exporter (development)
    - "jaeger": Jaeger exporter
    - "zipkin": Zipkin exporter
    - "otlp": OTLP exporter (HTTP or gRPC)
    """
    try:
        if exporter_type == "console":
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter
            return ConsoleSpanExporter()

        elif exporter_type == "jaeger":
            from opentelemetry.exporter.jaeger import JaegerExporter
            return JaegerExporter(
                agent_host_name=kwargs.get("host", "localhost"),
                agent_port=kwargs.get("port", 6831),
            )

        elif exporter_type == "zipkin":
            from opentelemetry.exporter.zipkin import ZipkinExporter
            return ZipkinExporter(
                endpoint=kwargs.get("endpoint", "http://localhost:9411/api/v2/spans"),
            )

        elif exporter_type == "otlp":
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )
            return OTLPSpanExporter(
                endpoint=kwargs.get("endpoint", "http://localhost:4318/v1/traces"),
                headers=kwargs.get("headers"),
            )

        elif exporter_type == "otlp_grpc":
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
                OTLPSpanExporter,
            )
            return OTLPSpanExporter(
                endpoint=kwargs.get("endpoint", "localhost:4317"),
            )

    except ImportError:
        pass

    return None


# ---------------------------------------------------------------------------
# FastAPI Integration
# ---------------------------------------------------------------------------

def instrument_fastapi(app) -> None:
    """Instrument FastAPI app with OpenTelemetry."""
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        FastAPIInstrumentor.instrument_app(app)
    except ImportError:
        pass


# ---------------------------------------------------------------------------
# Sampling Configuration
# ---------------------------------------------------------------------------

def configure_sampling(rate: float = 1.0) -> None:
    """Configure trace sampling rate."""
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

        if _tracer_provider:
            _tracer_provider.sampler = TraceIdRatioBased(rate)
    except ImportError:
        pass
