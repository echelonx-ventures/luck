"""Celery tasks for webhook delivery retries.

The beat scheduler calls ``process_pending_retries`` every 60 seconds.
This task delegates entirely to :class:`WebhookService` — no retry logic
is duplicated here (zero-duplication rule).
"""
import asyncio
import logging

from backend.apps.webhooks.service import WebhookService
from backend.core.celery_app import celery_app
from backend.core.database import async_session

logger = logging.getLogger(__name__)


@celery_app.task(name="backend.apps.webhooks.tasks.process_pending_retries")
def process_pending_retries():
    """Process pending webhook delivery retries.

    Finds all webhook_deliveries with status='pending' whose next_retry_at
    has passed, and re-attempts delivery via WebhookService.

    Scheduled by Celery beat every 60 seconds (webhook-retry in
    celery_app.py beat_schedule).
    """

    async def _run():
        async with async_session() as session:
            service = WebhookService(session)
            try:
                results = await service.process_pending_retries()
                logger.info(
                    "webhook retry cycle complete: %d deliveries processed",
                    len(results),
                )
                return results
            except Exception:
                logger.exception("webhook retry cycle failed")
                raise

    return asyncio.run(_run())