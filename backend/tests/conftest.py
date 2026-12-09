"""Shared test fixtures for the Luck platform backend."""
from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import AsyncGenerator, AsyncIterator
from pathlib import Path

# The unit-test rig runs WITHOUT a Redis server. Fail-closed rate limiting
# (the production default) would 503 every request; disable it for tests so
# the rest of the suite exercises the intended code paths. Production keeps
# LUCK_RATE_LIMITER_FAIL_CLOSED_ON_OUTAGE=true.
os.environ.setdefault("LUCK_RATE_LIMITER_FAIL_CLOSED_ON_OUTAGE", "false")

import pytest_asyncio
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Ensure the project root is on sys.path so both `from backend.…` and `from api.…` work.
ROOT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, ROOT)

from core.database import get_db

# ---------------------------------------------------------------------------
# Database cleanup — truncate all tables before each test
# ---------------------------------------------------------------------------

TABLES = ("report_jobs", "chat_sessions", "chat_messages", "astrologer_bookings", "astrologers", "astrologer_schedules", "astrologer_reviews", "audit_log", "users", "tenants", "platform_settings", "roles", "permissions", "role_permissions", "user_consents", "data_retention_policies", "purge_logs", "billing_plans", "subscriptions", "invoices", "payments", "usage_records", "webhook_events")


@pytest_asyncio.fixture
async def _engine() -> AsyncIterator[AsyncEngine]:
    """Shared test engine: creates all tables once, then truncates per-test."""
    # noinspection PyUnresolvedReferences
    from apps.ai_chat.models import AstrologerBooking, ChatMessage, ChatSession  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.astrologer_marketplace.models import (  # noqa: F401
        Astrologer,
        AstrologerReview,
        AstrologerSchedule,
    )

    # Import ALL models so enum types and columns are registered before create_all
    # noinspection PyUnresolvedReferences
    from apps.auth.models import User  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.billing.models import (  # noqa: F401
        BillingPlan,
        Invoice,
        Payment,
        Subscription,
        UsageRecord,
        WebhookEvent,
    )

    # noinspection PyUnresolvedReferences
    from apps.chart.models import BirthChart  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.dasha.models import DashaPeriod  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.rbac.models import Permission, Role, role_permissions  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.reports.models import ReportJob  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.settings.models import (  # noqa: F401
        AuditLog,
        DataRetentionPolicy,
        PlatformSetting,
        PurgeLog,
        UserConsent,
    )

    # noinspection PyUnresolvedReferences
    from apps.tenant.models import Tenant  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.transit.models import TransitReading  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.yoga.models import YogaReading  # noqa: F401
    from core.database import Base

    # Use a separate test database so tests don't wipe the running backend's data
    test_db_url = f"sqlite+aiosqlite:///{tempfile.gettempdir()}/luck_test.db"
    e = create_async_engine(test_db_url)
    async with e.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield e
    await e.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _truncate_tables(_engine: AsyncEngine) -> None:
    """Remove all data before each test so prior runs leave no residue."""
    from apps.settings.models import DEFAULT_SETTINGS, PlatformSetting
    from core.rate_limiter import reset_rate_limiter_cache
    from sqlalchemy import select

    reset_rate_limiter_cache()

    async with _engine.begin() as conn:
        # SQLite doesn't support TRUNCATE; use DELETE instead
        if _engine.dialect.name == "sqlite":
            for t in TABLES:
                await conn.execute(text(f'DELETE FROM "{t}"'))
            # sqlite_sequence may not exist on a fresh DB
            try:
                await conn.execute(text('DELETE FROM sqlite_sequence'))
            except (OperationalError, ProgrammingError):
                pass
        else:
            for t in TABLES:
                await conn.execute(text(f'TRUNCATE "{t}" RESTART IDENTITY CASCADE'))

    # Re-seed default platform settings so tests can read them.
    # Use a fresh connection so it doesn't compete with test sessions on _engine.
    async with _engine.begin() as conn:
        for key_, default_, category_, encrypted_, desc_ in DEFAULT_SETTINGS:
            existing = (await conn.execute(
                select(PlatformSetting).where(PlatformSetting.key == key_)
            )).scalar_one_or_none()
            if existing is None:
                val = default_.value if hasattr(default_, 'value') and not isinstance(default_, str) else default_
                await conn.execute(
                    PlatformSetting.__table__.insert().values(
                        key=key_,
                        category=category_,
                        value=str(val),
                        description=desc_,
                        is_secret=bool(encrypted_),
                    )
                )


# ---------------------------------------------------------------------------
# Database engine / session per test
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def session(_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Yield a clean DB session for direct DB operations; rolls back on exit."""
    _sm = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    async with _sm() as s:
        await s.begin()
        try:
            yield s
        finally:
            await s.rollback()


@pytest_asyncio.fixture
async def async_session(_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Yield a committed session on the shared test engine (for direct async DB tests)."""
    sm = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)
    async with sm() as s:
        await s.begin()
        try:
            yield s
            await s.commit()
        except Exception:
            await s.rollback()
            raise


# ---------------------------------------------------------------------------
# HTTP test client — one engine shared by the whole fixture lifetime
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """HTTP client backed by a private engine (cleaned on teardown).

    All HTTP requests during this fixture's lifetime share one engine, so
    data committed by one request is visible to the next.
    """
    import tempfile

    from api.app import create_application

    # noinspection PyUnresolvedReferences
    from apps.ai_chat.models import AstrologerBooking, ChatMessage, ChatSession  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.astrologer_marketplace.models import (  # noqa: F401
        Astrologer,
        AstrologerReview,
        AstrologerSchedule,
    )

    # Import ALL models so enum types and columns are registered before create_all
    # noinspection PyUnresolvedReferences
    from apps.auth.models import User  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.billing.models import (  # noqa: F401
        BillingPlan,
        Invoice,
        Payment,
        Subscription,
        UsageRecord,
        WebhookEvent,
    )

    # noinspection PyUnresolvedReferences
    from apps.chart.models import BirthChart  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.dasha.models import DashaPeriod  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.rbac.models import Permission, Role, role_permissions  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.reports.models import ReportJob  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.settings.models import (  # noqa: F401
        AuditLog,
        DataRetentionPolicy,
        PlatformSetting,
        PurgeLog,
        UserConsent,
    )

    # noinspection PyUnresolvedReferences
    from apps.tenant.models import Tenant  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.transit.models import TransitReading  # noqa: F401

    # noinspection PyUnresolvedReferences
    from apps.yoga.models import YogaReading  # noqa: F401
    from core.database import Base
    from core.rate_limiter import _limiter, reset_rate_limiter_cache

    reset_rate_limiter_cache()
    test_db_url = f"sqlite+aiosqlite:///{tempfile.gettempdir()}/luck_test.db"
    engine = create_async_engine(test_db_url, echo=False)
    _sm = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Create all tables in the test database
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Clear settings service cache for fresh test
    from apps.settings.service import settings_service
    settings_service.invalidate_cache()

    # Configure rate limiter to use test session maker
    _limiter.set_session_maker(_sm)

    async def _test_get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
        # SQLite doesn't support RLS, so just use the session without SET LOCAL
        async with _sm() as s:
            try:
                yield s
            except Exception as exc:
                # Don't catch HTTPException - let FastAPI handle it
                from fastapi import HTTPException
                if isinstance(exc, HTTPException):
                    raise
                import sys
                import traceback
                print(f"\n### _test_get_db caught: {type(exc).__name__}: {exc}", file=sys.stderr)
                traceback.print_exc()
                await s.rollback()
                raise
            finally:
                await s.commit()

    # Reset rate limiter state for this test (prevents 429 leaks across tests)
    from core.rate_limiter import reset_rate_limiter_cache
    reset_rate_limiter_cache()

    app_instance = create_application()
    app_instance.dependency_overrides[get_db] = _test_get_db
    # Store engine on app state for middleware to check dialect
    app_instance.state.engine = engine

    async with AsyncClient(
        transport=ASGITransport(app=app_instance), base_url="http://test"
    ) as c:
        yield c

    await engine.dispose()


@pytest_asyncio.fixture
async def auth_client(client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client logged in as a user (read-only permissions).

    Registers and logs in via HTTP on the *client* fixture (same DB engine),
    then returns a fresh AsyncClient on the same app (same engine).
    ``client`` is used only for the registration/login HTTP calls; the
    returned client also shares the same engine.
    """
    # Find the app that *client* uses — it's the underlying transport's app.
    # We need the same app instance (with the same dependency_overrides).
    app = client._transport.app  # type: ignore[union-attr]

    # Register user
    resp = await client.post("/api/v1/auth/register", json={
        "email": "auth_user@test.com",
        "password": "Auth@x9kLmPqRs",
        "name": "Auth User",
        "role": "user",
    })
    assert resp.status_code == 201, f"Register failed: {resp.text}"

    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "auth_user@test.com",
        "password": "Auth@x9kLmPqRs",
    })
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac


@pytest_asyncio.fixture
async def admin_client(client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client logged in as an admin (full permissions).

    Registers and logs in via HTTP on the *client* fixture (same DB engine),
    then returns a fresh AsyncClient on the same app (same engine).
    """
    app = client._transport.app  # type: ignore[union-attr]

    # Register admin
    resp = await client.post("/api/v1/auth/register", json={
        "email": "admin_user@test.com",
        "password": "AdminClient@x9kLm!",
        "name": "Admin User",
        "role": "admin",
    })
    assert resp.status_code == 201, f"Register failed: {resp.text}"

    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "admin_user@test.com",
        "password": "AdminClient@x9kLm!",
    })
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["access_token"]

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac
