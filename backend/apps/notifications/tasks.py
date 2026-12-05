"""Celery tasks for notifications."""

from __future__ import annotations

from celery import shared_task
from sqlalchemy import select

from core.celery_app import celery_app
from core.database import async_session_maker
from apps.notifications.service import NotificationService
from apps.notifications.models import NotificationType
from apps.notifications.schemas import NotificationCreate


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_notification(self, user_id: int, type: str, title: str, message: str | None = None, link: str | None = None) -> dict:
    """Send in-app notification asynchronously."""
    import asyncio

    async def _run():
        async with async_session_maker() as session:
            notif_service = NotificationService(session)
            notif_type = NotificationType(type)
            notif = await notif_service.create(NotificationCreate(
                user_id=user_id,
                type=notif_type,
                title=title,
                message=message,
                link=link,
            ))
            await session.commit()
            return {"success": True, "notification_id": notif.id}

    return asyncio.run(_run())


@shared_task
def send_bulk_notifications(user_ids: list[int], type: str, title: str, message: str | None = None, link: str | None = None) -> dict:
    """Send notification to multiple users."""
    import asyncio

    async def _run():
        async with async_session_maker() as session:
            notif_service = NotificationService(session)
            notif_type = NotificationType(type)
            created = 0
            for user_id in user_ids:
                await notif_service.create(NotificationCreate(
                    user_id=user_id,
                    type=notif_type,
                    title=title,
                    message=message,
                    link=link,
                ))
                created += 1
            await session.commit()
            return {"success": True, "created": created}

    return asyncio.run(_run())


@shared_task
def cleanup_old_notifications(days: int = 90) -> dict:
    """Clean up old read notifications."""
    import asyncio
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import delete

    async def _run():
        async with async_session_maker() as session:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)

            result = await session.execute(
                delete(Notification).where(
                    Notification.is_read == True,
                    Notification.read_at < cutoff,
                )
            )
            await session.commit()
            return {"deleted": result.rowcount}

    return asyncio.run(_run())


@shared_task
def send_report_ready_notification(user_id: int, report_type: str, report_id: str, file_url: str) -> dict:
    """Send notification when report is ready."""
    return send_notification.delay(
        user_id=user_id,
        type="report_ready",
        title="Report Ready",
        message=f"Your {report_type.replace('_', ' ').title()} report is ready for download.",
        link=f"/reports/{report_id}/download",
    )


@shared_task
def send_report_failed_notification(user_id: int, report_type: str, report_id: str, error: str) -> dict:
    """Send notification when report generation fails."""
    return send_notification.delay(
        user_id=user_id,
        type="report_failed",
        title="Report Generation Failed",
        message=f"Your {report_type.replace('_', ' ').title()} report could not be generated: {error}",
        link=None,
    )