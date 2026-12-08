"""Tests for the Celery worker wiring (DEP18).

Requirements:
- backend/apps/webhooks/tasks.py must exist (autodiscover references it)
- Celery app must include webhooks.tasks in imports
- docker-compose files must define a worker service running celery
- The worker must be able to process pending webhook retries
"""
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND = REPO_ROOT / "backend"
COMPOSE_PROD = REPO_ROOT / "docker-compose.prod.yml"
COMPOSE_LOCAL = REPO_ROOT / "docker-compose.local.yml"


class TestWebhooksTasksModule:
    def test_webhooks_tasks_module_exists(self):
        path = BACKEND / "apps" / "webhooks" / "tasks.py"
        assert path.exists(), "backend/apps/webhooks/tasks.py must exist (celery autodiscover references it)"

    def test_webhooks_tasks_define_process_pending_retries(self):
        path = BACKEND / "apps" / "webhooks" / "tasks.py"
        text = path.read_text()
        assert "process_pending_retries" in text, (
            "webhooks/tasks.py must define the process_pending_retries task "
            "(referenced by celery beat_schedule)"
        )

    def test_webhooks_tasks_use_webhookservice(self):
        path = BACKEND / "apps" / "webhooks" / "tasks.py"
        text = path.read_text()
        assert "WebhookService" in text, (
            "process_pending_retries must use WebhookService.process_pending_retries "
            "so retry logic is not duplicated"
        )

    def test_no_duplicate_retry_logic(self):
        """The task must delegate to the service, not reimplement retry."""
        path = BACKEND / "apps" / "webhooks" / "tasks.py"
        text = path.read_text()
        # The task should call the service method, not contain its own
        # HTTP delivery loop
        assert "process_pending_retries" in text
        assert "httpx" not in text, (
            "webhooks/tasks.py must not do HTTP delivery itself — "
            "delegate to WebhookService (zero duplication)"
        )


class TestCeleryAppConfiguration:
    def test_celery_app_includes_webhooks_tasks(self):
        path = BACKEND / "core" / "celery_app.py"
        text = path.read_text()
        assert '"apps.webhooks.tasks"' in text or "'apps.webhooks.tasks'" in text, (
            "celery_app.py imports tuple must include apps.webhooks.tasks"
        )

    def test_beat_schedule_references_webhook_retry(self):
        path = BACKEND / "core" / "celery_app.py"
        text = path.read_text()
        assert "webhook-retry" in text
        assert "process_pending_retries" in text


class TestComposeWorkerServices:
    def _load(self, path: Path) -> dict:
        with open(path) as f:
            return yaml.safe_load(f)

    def test_prod_compose_has_worker_service(self):
        compose = self._load(COMPOSE_PROD)
        assert "worker" in compose["services"], (
            "docker-compose.prod.yml must define a celery worker service"
        )

    def test_prod_worker_runs_celery(self):
        compose = self._load(COMPOSE_PROD)
        worker = compose["services"]["worker"]
        cmd = " ".join(worker.get("command", [])) if isinstance(worker.get("command"), list) else str(worker.get("command", ""))
        assert "celery" in cmd, f"worker command must run celery, got: {cmd}"
        assert "worker" in cmd

    def test_prod_compose_has_beat_service(self):
        compose = self._load(COMPOSE_PROD)
        assert "beat" in compose["services"], (
            "docker-compose.prod.yml must define a celery beat service "
            "(schedules webhook retries + retention purges)"
        )

    def test_beat_runs_celery_beat(self):
        compose = self._load(COMPOSE_PROD)
        beat = compose["services"]["beat"]
        cmd = " ".join(beat.get("command", [])) if isinstance(beat.get("command"), list) else str(beat.get("command", ""))
        assert "beat" in cmd, f"beat command must run celery beat, got: {cmd}"

    def test_local_compose_has_worker_service(self):
        compose = self._load(COMPOSE_LOCAL)
        assert "worker" in compose["services"], (
            "docker-compose.local.yml must define a celery worker service"
        )