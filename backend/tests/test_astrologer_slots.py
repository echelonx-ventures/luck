"""Tests for real astrologer slot availability (step S4).

Requirements:
- Slots are derived from the astrologer's ACTIVE recurring schedule rows
  (day_of_week + start_time/end_time), not a fixed 9-18 mock grid.
- Slots honour the schedule's valid_from/valid_until window.
- Booked (pending/confirmed) slots are excluded; cancelled bookings do
  not block a slot.
- An astrologer with no schedule for that weekday gets no slots.
- Unknown astrologer id → 404.
"""

from datetime import datetime, time, timedelta, timezone

import pytest
from httpx import AsyncClient

from apps.ai_chat.models import AstrologerBooking
from apps.astrologer_marketplace.models import Astrologer, AstrologerSchedule


async def _register(client: AsyncClient, email: str, password: str = "SlotPass@x9kLm1"):
    resp = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "name": "Slot Test",
        "role": "user",
    })
    assert resp.status_code == 201


async def _login_headers(client: AsyncClient, email: str,
                         password: str = "SlotPass@x9kLm1") -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={
        "email": email, "password": password,
    })
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _db_session(client: AsyncClient):
    """AsyncSession bound to the SAME database the app writes to.

    Returns (session, agen) so the caller can close the generator
    when done, preventing IllegalStateChangeError on aiosqlite.
    """
    from starlette.requests import Request

    app = client._transport.app  # type: ignore[union-attr]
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


async def _make_astrologer(client: AsyncClient, name: str = "Slot Astro") -> tuple[Astrologer, dict[str, str]]:
    """Create a marketplace astrologer owned by a fresh registered user.

    The astrologer gets its own tenant (matching the owner user's tenant)
    so the tenant-scoped session can see it.
    """
    email = f"{name.lower().replace(' ', '-')}-{datetime.now().timestamp()}@test.com"
    await _register(client, email)
    headers = await _login_headers(client, email)
    session, agen = await _db_session(client)
    try:
        from apps.auth.models import User
        from apps.tenant.models import Tenant
        from sqlalchemy import select
        res = await session.execute(select(User).where(User.email == email))
        user = res.scalar_one_or_none()
        tenant = Tenant(
            name=name,
            slug=f"{name.lower().replace(' ', '-')}-{int(datetime.now().timestamp())}",
        )
        session.add(tenant)
        await session.commit()
        await session.refresh(tenant)
        user.tenant_id = tenant.id
        astro = Astrologer(
            user_id=user.id,
            tenant_id=tenant.id,
            display_name=name,
            buffer_minutes_between_sessions=0,
        )
        session.add(astro)
        await session.commit()
        await session.refresh(astro)
        return astro, headers
    finally:
        await agen.aclose()


async def _add_schedule(client: AsyncClient, astro_id, day_of_week: int,
                        start: time, end: time, **kwargs) -> None:
    session, agen = await _db_session(client)
    try:
        session.add(AstrologerSchedule(
            astrologer_id=astro_id,
            day_of_week=day_of_week,
            start_time=start,
            end_time=end,
            **kwargs,
        ))
        await session.commit()
    finally:
        await agen.aclose()


async def _book(client: AsyncClient, astro_id, scheduled_at: datetime,
                status: str = "confirmed", name: str = "Slot Astro") -> None:
    from apps.auth.models import User
    session, agen = await _db_session(client)
    try:
        from sqlalchemy import select
        # Bookings must belong to the SAME tenant as the astrologer so the
        # tenant-scoped session can see them.
        astro = (await session.execute(select(Astrologer).where(Astrologer.id == astro_id))).scalar_one()
        booker = (await session.execute(select(User).where(User.tenant_id == astro.tenant_id).limit(1))).scalar_one()
        session.add(AstrologerBooking(
            user_id=booker.id,
            tenant_id=booker.tenant_id,
            astrologer_id=str(astro_id),
            astrologer_name=name,
            scheduled_at=scheduled_at,
            duration_minutes=30,
            status=status,
        ))
        await session.commit()
    finally:
        await agen.aclose()


@pytest.mark.asyncio
async def test_slots_follow_schedule_window(client: AsyncClient):
    """Slots come from the schedule's start/end times, not a mock grid."""
    astro, headers = await _make_astrologer(client, "Win Astro")
    # A Wednesday (2) 10:00-12:00 schedule
    await _add_schedule(client, astro.id, 2, time(10, 0), time(12, 0))
    # 2026-12-09 is a Wednesday
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-09T00:00:00", "duration_minutes": 30},
        headers=headers,
    )
    assert resp.status_code == 200
    slots = [datetime.fromisoformat(s) for s in resp.json()]
    assert len(slots) == 4  # 10:00, 10:30, 11:00, 11:30
    assert slots[0].hour == 10
    assert slots[-1].hour == 11
    assert all(10 <= s.hour < 12 for s in slots)


@pytest.mark.asyncio
async def test_no_slots_without_schedule(client: AsyncClient):
    """An astrologer with no schedule for that weekday gets no slots."""
    astro, headers = await _make_astrologer(client, "No Sched Astro")
    await _add_schedule(client, astro.id, 2, time(10, 0), time(12, 0))  # Wed only
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-10T00:00:00", "duration_minutes": 30},  # Thursday
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_booked_slot_excluded(client: AsyncClient):
    """A pending/confirmed booking removes its slot from availability."""
    astro, headers = await _make_astrologer(client, "Booked Astro")
    await _add_schedule(client, astro.id, 2, time(10, 0), time(11, 0))
    booked_at = datetime(2026, 12, 9, 10, 30, tzinfo=timezone.utc)
    await _book(client, astro.id, booked_at)
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-09T00:00:00", "duration_minutes": 30},
        headers=headers,
    )
    assert resp.status_code == 200
    slots = [datetime.fromisoformat(s) for s in resp.json()]
    # 10:00 and 10:30 were the window; 10:30 booked → only 10:00 left
    assert len(slots) == 1
    assert slots[0].hour == 10 and slots[0].minute == 0


@pytest.mark.asyncio
async def test_cancelled_booking_does_not_block_slot(client: AsyncClient):
    """Cancelled bookings release the slot again."""
    astro, headers = await _make_astrologer(client, "Cancel Astro")
    await _add_schedule(client, astro.id, 2, time(10, 0), time(11, 0))
    from datetime import timezone
    booked_at = datetime(2026, 12, 9, 10, 30, tzinfo=timezone.utc)
    await _book(client, astro.id, booked_at, status="cancelled")
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-09T00:00:00", "duration_minutes": 30},
        headers=headers,
    )
    assert resp.status_code == 200
    slots = resp.json()
    assert len(slots) == 2


@pytest.mark.asyncio
async def test_schedule_validity_window_respected(client: AsyncClient):
    """Schedules outside valid_from/valid_until are ignored."""
    astro, headers = await _make_astrologer(client, "Valid Astro")
    await _add_schedule(
        client, astro.id, 2, time(10, 0), time(12, 0),
        valid_from=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-09T00:00:00", "duration_minutes": 30},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_inactive_schedule_ignored(client: AsyncClient):
    """Inactive schedule rows do not produce slots."""
    astro, headers = await _make_astrologer(client, "Inactive Astro")
    await _add_schedule(client, astro.id, 2, time(10, 0), time(12, 0), is_active=False)
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{astro.id}/slots",
        params={"date": "2026-12-09T00:00:00", "duration_minutes": 30},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_unknown_astrologer_404(client: AsyncClient):
    """An unknown astrologer id is a 404, not an empty slot list."""
    import time as _t
    email = f"unknown-astro-{_t.time_ns()}@test.com"
    await _register(client, email)
    headers = await _login_headers(client, email)
    import uuid
    resp = await client.get(
        f"/api/v1/ai-chat/astrologers/{uuid.uuid4()}/slots",
        params={"date": "2026-12-09T00:00:00"},
        headers=headers,
    )
    assert resp.status_code == 404