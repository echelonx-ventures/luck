"""Tests for production-readiness fixes: LLM fallback, seeder admin guard,
docker entrypoint, RLS migration table list, and tenant context params."""

from __future__ import annotations

from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent


# ---------------------------------------------------------------------------
# 1. LLM fallback in ai_chat service
# ---------------------------------------------------------------------------


class TestLLMFallback:
    """_call_llm must return a marked fallback when no LLM server is set,
    and must attempt a real HTTP call when LUCK_LLM_API_URL is configured."""

    async def test_fallback_response_marked_when_no_llm_configured(self, monkeypatch):
        from apps.ai_chat import service
        from core.config import settings

        monkeypatch.setattr(settings, "llm_api_url", "", raising=False)

        response, tokens, model = await service._call_llm(
            [{"role": "user", "content": "What does Jupiter transit mean?"}]
        )

        assert "No LLM server configured" in response
        assert "LUCK_LLM_API_URL" in response
        assert tokens > 0
        assert model  # model id returned even for fallback

    async def test_fallback_empty_message_list(self, monkeypatch):
        from apps.ai_chat import service
        from core.config import settings

        monkeypatch.setattr(settings, "llm_api_url", "", raising=False)

        response, tokens, _ = await service._call_llm([])
        assert "No LLM server configured" in response
        assert tokens >= 0

    async def test_http_call_used_when_api_url_set(self, monkeypatch):
        from apps.ai_chat import service
        from core.config import settings

        monkeypatch.setattr(settings, "llm_api_url", "http://llm.test/v1", raising=False)
        monkeypatch.setattr(settings, "llm_api_key", "k", raising=False)
        monkeypatch.setattr(settings, "llm_model", "test-model", raising=False)

        captured: dict = {}

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "choices": [{"message": {"content": "Real LLM answer about Jupiter."}}],
                    "usage": {"total_tokens": 42},
                    "model": "test-model",
                }

        class FakeClient:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                captured["url"] = url
                captured["json"] = json
                captured["headers"] = headers
                return FakeResponse()

        monkeypatch.setattr("httpx.AsyncClient", FakeClient)

        response, tokens, model = await service._call_llm(
            [{"role": "user", "content": "hello"}]
        )

        assert response == "Real LLM answer about Jupiter."
        assert tokens == 42
        assert model == "test-model"
        assert captured["url"] == "http://llm.test/v1/chat/completions"
        assert captured["headers"]["Authorization"] == "Bearer k"
        assert captured["json"]["model"] == "test-model"

    async def test_fallback_on_http_error(self, monkeypatch):
        from apps.ai_chat import service
        from core.config import settings

        monkeypatch.setattr(settings, "llm_api_url", "http://llm.test/v1", raising=False)

        class BrokenClient:
            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, *a, **k):
                raise ConnectionError("server down")

        monkeypatch.setattr("httpx.AsyncClient", BrokenClient)

        response, _, _ = await service._call_llm(
            [{"role": "user", "content": "hello"}]
        )
        assert "No LLM server configured" in response  # graceful fallback

    def test_settings_has_llm_fields(self):
        from core.config import Settings

        s = Settings()
        assert hasattr(s, "llm_api_url")
        assert hasattr(s, "llm_api_key")
        assert hasattr(s, "llm_model")
        assert hasattr(s, "llm_timeout_seconds")


# ---------------------------------------------------------------------------
# 2. Seeder admin guard
# ---------------------------------------------------------------------------


class TestSeederAdminGuard:
    """seed_admin_user must refuse to create a default-password admin in
    production unless ADMIN_PASSWORD is explicitly provided."""

    async def test_refuses_default_admin_without_password_in_prod(self, async_session, monkeypatch):
        from core import seeder
        from core.config import settings

        monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
        monkeypatch.setattr(settings, "debug", False, raising=False)

        from apps.tenant.models import Tenant

        tenant = Tenant(name="prod-test", slug="prod-test")
        async_session.add(tenant)
        await async_session.flush()

        with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
            await seeder.seed_admin_user(async_session, tenant, settings)

    async def test_creates_admin_with_env_password(self, async_session, monkeypatch):
        from core import seeder
        from core.config import settings

        monkeypatch.setenv("ADMIN_PASSWORD", "Str0ng-Env-Passw0rd!")
        monkeypatch.setattr(settings, "debug", False, raising=False)

        from apps.tenant.models import Tenant

        tenant = Tenant(name="prod-test-2", slug="prod-test-2")
        async_session.add(tenant)
        await async_session.flush()

        admin = await seeder.seed_admin_user(async_session, tenant, settings)
        assert admin.email == "admin@localhost"
        assert admin.role == "admin"

    async def test_debug_allows_default_password(self, async_session, monkeypatch):
        from core import seeder
        from core.config import settings

        monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
        monkeypatch.setattr(settings, "debug", True, raising=False)

        from apps.tenant.models import Tenant

        tenant = Tenant(name="dev-test", slug="dev-test")
        async_session.add(tenant)
        await async_session.flush()

        admin = await seeder.seed_admin_user(async_session, tenant, settings)
        assert admin.email == "admin@localhost"


# ---------------------------------------------------------------------------
# 3. Docker entrypoint runs migrations unless skipped
# ---------------------------------------------------------------------------


class TestDockerEntrypoint:
    def test_entrypoint_file_exists_and_execs_command(self):
        entry = BACKEND_ROOT / "docker-entrypoint.sh"
        assert entry.exists()
        content = entry.read_text()
        assert "alembic upgrade head" in content
        assert 'exec "$@"' in content
        assert "LUCK_SKIP_MIGRATIONS" in content

    def test_backend_dockerfile_uses_entrypoint_and_has_curl(self):
        content = (BACKEND_ROOT / "Dockerfile").read_text()
        assert "docker-entrypoint.sh" in content
        assert "curl" in content  # compose healthchecks need it


# ---------------------------------------------------------------------------
# 4. RLS migration status - migration 010 removed (tables don't exist yet)
# ---------------------------------------------------------------------------


class TestRLSMigration:
    """Migration 010 adds RLS to the remaining tenant-scoped tables that were
    not covered by migration 008. All referenced tables exist in models.py."""

    def test_migration_010_exists(self):
        """Migration 010 should exist and enable RLS on remaining tables."""
        mig = BACKEND_ROOT / "alembic/versions/010_rls_remaining_tables.py"
        assert mig.exists(), "Migration 010 should exist"
        content = mig.read_text()
        assert 'revision = "010_rls_remaining"' in content
        assert 'current_tenant_id()' in content
        # The code generates ALTER TABLE via op.execute with f-strings;
        # check for the table names that prove migration 010 covers them
        assert 'chat_sessions' in content
        assert 'astrologers' in content
        assert 'chat_messages' in content

    def test_migration_009_exists(self):
        """Migration 009 (fix_user_tenant_fk) should still exist."""
        mig = BACKEND_ROOT / "alembic/versions/009_fix_user_tenant_fk.py"
        assert mig.exists(), "Migration 009 should exist"
        content = mig.read_text()
        assert 'revision = "009"' in content

    def test_migration_010_tables_exist_in_models(self):
        """Every table referenced by migration 010 exists in the model layer."""
        mig = BACKEND_ROOT / "alembic/versions/010_rls_remaining_tables.py"
        content = mig.read_text()
        import re
        # Parse ALL table names referenced in the migration: both inline
        # op.execute(...) calls and the tenant_tables Python list variable.
        tables_in_migration = set(
            re.findall(
                r'ALTER TABLE[\s]+(\w+)\s+ENABLE ROW LEVEL SECURITY',
                content,
            )
        )
        # Also parse the tenant_tables list literal
        list_match = re.search(
            r'tenant_tables\s*=\s*\[(.*?)\]', content, re.DOTALL
        )
        if list_match:
            tables_in_migration.update(
                re.findall(r'"([^"]+)"', list_match.group(1))
            )
        assert len(tables_in_migration) >= 16

        # Collect all __tablename__ from model files
        model_tables = set()
        for model_file in BACKEND_ROOT.glob("apps/*/models.py"):
            text = model_file.read_text()
            model_tables.update(re.findall(r'__tablename__\s*=\s*["\'](\w+)["\']', text))

        missing = [t for t in tables_in_migration if t not in model_tables]
        assert not missing, f"Tables in migration 010 not found in models: {missing}"


# ---------------------------------------------------------------------------
# 5. Tenant context uses parameterised set_config (no f-string SQL)
# ---------------------------------------------------------------------------


class TestTenantContextSQL:
    def test_database_uses_set_config_with_params(self):
        content = (BACKEND_ROOT / "core/database.py").read_text()
        assert "set_config('app.current_tenant_id'" in content
        assert "f\"SET LOCAL" not in content
        assert "f'SET LOCAL" not in content
