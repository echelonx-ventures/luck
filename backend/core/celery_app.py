"""Celery application configuration for async task processing."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab
from core.config import settings


def create_celery_app() -> Celery:
    """Create and configure Celery app."""
    app = Celery("luck")

    # Broker and backend from settings
    app.conf.broker_url = settings.redis_url
    app.conf.result_backend = settings.redis_url

    # Serialization
    app.conf.task_serializer = "json"
    app.conf.result_serializer = "json"
    app.conf.accept_content = ["json"]

    # Timezone
    app.conf.timezone = "UTC"
    app.conf.enable_utc = True

    # Task routing
    app.conf.task_routes = {
        "apps.reports.tasks.*": {"queue": "reports"},
        "apps.notifications.tasks.*": {"queue": "notifications"},
        "apps.webhooks.tasks.*": {"queue": "webhooks"},
    }

    # Task execution
    app.conf.task_acks_late = True
    app.conf.task_reject_on_worker_lost = True
    app.conf.worker_prefetch_multiplier = 1

    # Result expiration
    app.conf.result_expires = 3600  # 1 hour

    # Beat schedule for periodic tasks
    app.conf.beat_schedule = {
        "webhook-retry": {
            "task": "apps.webhooks.tasks.process_pending_retries",
            "schedule": 60.0,  # Every 60 seconds
        },
        "cleanup-old-report-files": {
            "task": "apps.reports.tasks.cleanup_old_reports",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
        "cleanup-old-notifications": {
            "task": "apps.notifications.tasks.cleanup_old_notifications",
            "schedule": crontab(hour=3, minute=0),  # Daily at 3 AM
        },
    }

    # Auto-discover tasks
    app.autodiscover_tasks([
        "apps.reports.tasks",
        "apps.notifications.tasks",
        "apps.webhooks.tasks",
    ])

    return app


celery_app = create_celery_app()


@celery_app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery setup."""
    print(f"Request: {self.request!r}")
