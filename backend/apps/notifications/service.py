"""Service layer for in-app notifications."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select, func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Notification, NotificationType
from .schemas import NotificationCreate


class NotificationService:
    """CRUD for user notifications."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: NotificationCreate) -> Notification:
        """Create a new notification."""
        notif_type = NotificationType(data.type) if isinstance(data.type, str) else data.type
        notif = Notification(
            user_id=data.user_id,
            type=notif_type,
            title=data.title,
            message=data.message,
            link=data.link,
            is_read=False,
        )
        self.session.add(notif)
        await self.session.flush()
        return notif

    async def list_for_user(
        self, user_id: int, *, unread_only: bool = False, limit: int = 50, offset: int = 0
    ) -> tuple[list[Notification], int, int]:
        """Return (notifications, total, unread_count)."""
        # Unread count
        unread_result = await self.session.execute(
            select(sa_func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read == False,  # noqa: E712
            )
        )
        unread_count: int = unread_result.scalar() or 0

        # Total count
        base_q = select(sa_func.count(Notification.id)).where(Notification.user_id == user_id)
        if unread_only:
            base_q = base_q.where(Notification.is_read == False)  # noqa: E712
        total_result = await self.session.execute(base_q)
        total: int = total_result.scalar() or 0

        # Items
        q = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if unread_only:
            q = q.where(Notification.is_read == False)  # noqa: E712
        result = await self.session.execute(q)
        items = list(result.scalars().all())
        return items, total, unread_count

    async def mark_read(self, notification_id: int, user_id: int) -> Optional[Notification]:
        """Mark a single notification as read. Returns None if not found."""
        from datetime import datetime, timezone

        result = await self.session.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        notif = result.scalar_one_or_none()
        if notif:
            notif.is_read = True
            notif.read_at = datetime.now(timezone.utc)
            await self.session.flush()
        return notif

    async def mark_all_read(self, user_id: int) -> int:
        """Mark all notifications for a user as read. Returns count updated."""
        from datetime import datetime, timezone

        result = await self.session.execute(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read == False,  # noqa: E712
            )
        )
        notifs = list(result.scalars().all())
        now = datetime.now(timezone.utc)
        for n in notifs:
            n.is_read = True
            n.read_at = now
        await self.session.flush()
        return len(notifs)