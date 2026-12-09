"""Tests for chart context injection into AI chat system prompt (step S5).

Requirements:
- When a chat session has a context_chart_id, the system prompt must
  include the chart's birth data (name, date, time, location, timezone,
  ayanamsa, house system).
- When no chart is linked, the system prompt is unchanged.
- When the chart_id points to a missing chart, the prompt is unchanged
  (no crash).
"""

import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from starlette.requests import Request

from apps.chart.models import BirthChart


async def _register(client: AsyncClient, email: str, password: str = "ChartCtx@x7pQ"):
    resp = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "name": "Chart Test",
        "role": "user",
    })
    assert resp.status_code == 201


async def _login_headers(client: AsyncClient, email: str, password: str = "ChartCtx@x7pQ") -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _db_session(client: AsyncClient):
    """AsyncSession bound to the SAME database the app writes to."""
    app = client._transport.app
    from core.database import get_db as _get_db
    override = app.dependency_overrides[_get_db]
    dummy_scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [],
        "query_string": b"",
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "scheme": "http",
        "root_path": "",
    }
    request = Request(dummy_scope)
    agen = override(request)
    session = await agen.__anext__()
    return session, agen


async def _create_chart(client: AsyncClient, email: str) -> BirthChart:
    """Create a birth chart for the user and return it."""
    session, agen = await _db_session(client)
    try:
        from apps.auth.models import User
        from apps.tenant.models import Tenant
        from sqlalchemy import select

        user = (await session.execute(select(User).where(User.email == email))).scalar_one()
        if not user.tenant_id:
            tenant = Tenant(name=f"ct-{uuid.uuid4().hex[:8]}", slug=f"ct-{uuid.uuid4().hex[:8]}")
            session.add(tenant)
            await session.commit()
            await session.refresh(tenant)
            user.tenant_id = tenant.id
            await session.commit()

        chart = BirthChart(
            user_id=user.id,
            tenant_id=user.tenant_id,
            name="Test Native",
            birth_year=1990,
            birth_month=5,
            birth_day=15,
            birth_hour=10.0,
            birth_minute=30.0,
            birth_second=0.0,
            birth_latitude=28.6139,
            birth_longitude=77.2090,
            timezone="Asia/Kolkata",
            ayanamsa="lahiri",
            house_system="placidus",
        )
        session.add(chart)
        await session.commit()
        await session.refresh(chart)
        return chart
    finally:
        await agen.aclose()


async def _ensure_tenant(client: AsyncClient, email: str) -> None:
    """Ensure the user has a tenant (required for AI chat session creation)."""
    session, agen = await _db_session(client)
    try:
        from apps.auth.models import User
        from apps.tenant.models import Tenant
        from sqlalchemy import select

        user = (await session.execute(select(User).where(User.email == email))).scalar_one()
        if not user.tenant_id:
            tenant = Tenant(name=f"ct-{uuid.uuid4().hex[:8]}", slug=f"ct-{uuid.uuid4().hex[:8]}")
            session.add(tenant)
            await session.commit()
            await session.refresh(tenant)
            user.tenant_id = tenant.id
            await session.commit()
    finally:
        await agen.aclose()


@pytest.mark.asyncio
async def test_chart_context_injected_into_system_prompt(client: AsyncClient):
    """System prompt includes chart birth data when context_chart_id is set."""
    email = f"chart-ctx-{uuid.uuid4().hex[:8]}@test.com"
    await _register(client, email)
    headers = await _login_headers(client, email)
    await _ensure_tenant(client, email)
    chart = await _create_chart(client, email)

    # Create a chat session linked to the chart
    resp = await client.post(
        "/api/v1/ai-chat/sessions",
        json={"title": "Chart Test Session", "context_chart_id": str(chart.id)},
        headers=headers,
    )
    assert resp.status_code == 201
    session_id = resp.json()["id"]

    # Add a message — this triggers _build_context_messages internally
    resp = await client.post(
        f"/api/v1/ai-chat/sessions/{session_id}/messages",
        json={"content": "What does my chart say about career?", "role": "user"},
        headers=headers,
    )
    assert resp.status_code == 201

    # Verify the chart context is in the system prompt by checking the
    # session's internal state — we test via the service function directly.
    session_db, agen = await _db_session(client)
    try:
        from apps.ai_chat.models import ChatSession
        from apps.ai_chat.service import _build_context_messages
        from sqlalchemy import select

        chat_session = (
            await session_db.execute(
                select(ChatSession).where(ChatSession.id == uuid.UUID(session_id))
            )
        ).scalar_one()
        chat_session.context_chart_id = uuid.UUID(str(chart.id))

        messages = await _build_context_messages(session_db, chat_session)
        system_msg = messages[0]
        assert system_msg["role"] == "system"
        assert "Test Native" in system_msg["content"]
        assert "15-05-1990" in system_msg["content"]
        assert "Asia/Kolkata" in system_msg["content"]
        assert "lahiri" in system_msg["content"]
    finally:
        await agen.aclose()


@pytest.mark.asyncio
async def test_no_chart_context_without_link(client: AsyncClient):
    """System prompt is unchanged when no chart is linked."""
    email = f"no-chart-{uuid.uuid4().hex[:8]}@test.com"
    await _register(client, email)
    headers = await _login_headers(client, email)
    await _ensure_tenant(client, email)

    # Create a session WITHOUT a chart
    resp = await client.post(
        "/api/v1/ai-chat/sessions",
        json={"title": "No Chart Session"},
        headers=headers,
    )
    assert resp.status_code == 201
    session_id = resp.json()["id"]

    session_db, agen = await _db_session(client)
    try:
        from apps.ai_chat.models import ChatSession
        from apps.ai_chat.service import _build_context_messages, ASTROLOGY_SYSTEM_PROMPT
        from sqlalchemy import select

        chat_session = (
            await session_db.execute(
                select(ChatSession).where(ChatSession.id == uuid.UUID(session_id))
            )
        ).scalar_one()

        messages = await _build_context_messages(session_db, chat_session)
        system_msg = messages[0]
        assert system_msg["role"] == "system"
        assert "Birth Chart Context" not in system_msg["content"]
    finally:
        await agen.aclose()


@pytest.mark.asyncio
async def test_missing_chart_id_no_crash(client: AsyncClient):
    """When context_chart_id points to a missing chart, no crash."""
    email = f"missing-chart-{uuid.uuid4().hex[:8]}@test.com"
    await _register(client, email)
    headers = await _login_headers(client, email)
    await _ensure_tenant(client, email)

    resp = await client.post(
        "/api/v1/ai-chat/sessions",
        json={"title": "Missing Chart Session", "context_chart_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert resp.status_code == 201
    session_id = resp.json()["id"]

    session_db, agen = await _db_session(client)
    try:
        from apps.ai_chat.models import ChatSession
        from apps.ai_chat.service import _build_context_messages
        from sqlalchemy import select

        chat_session = (
            await session_db.execute(
                select(ChatSession).where(ChatSession.id == uuid.UUID(session_id))
            )
        ).scalar_one()

        messages = await _build_context_messages(session_db, chat_session)
        system_msg = messages[0]
        assert system_msg["role"] == "system"
        # No crash, no chart context injected
        assert "Birth Chart Context" not in system_msg["content"]
    finally:
        await agen.aclose()