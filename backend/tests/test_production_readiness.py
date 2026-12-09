"""Tests for production-readiness fixes: LLM fallback, seeder admin guard,
docker entrypoint, RLS migration table list, tenant context params,
a single-head Alembic migration graph, and encryption-key guards."""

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


# ---------------------------------------------------------------------------
# 6. Alembic migration graph must have exactly one head
# ---------------------------------------------------------------------------


class TestAlembicSingleHead:
    """`alembic upgrade head` fails when the version graph has multiple
    heads, which would crash every fresh deployment at container start."""

    @staticmethod
    def _parse_graph() -> tuple[dict[str, str], set[str]]:
        import re

        versions_dir = BACKEND_ROOT / "alembic" / "versions"
        revisions: dict[str, str] = {}
        downs: set[str] = set()
        for path in versions_dir.glob("*.py"):
            content = path.read_text()
            rev_match = re.search(
                r"^revision(?::\s*[^=]+)?\s*=\s*[\"']([^\"']+)[\"']", content, re.M
            )
            assert rev_match, f"{path.name}: no revision identifier found"
            revisions[rev_match.group(1)] = path.name
            down_match = re.search(
                r"^down_revision(?::\s*[^=]+)?\s*=\s*(.+)$", content, re.M
            )
            if down_match:
                downs.update(re.findall(r"[\"']([^\"']+)[\"']", down_match.group(1)))
        return revisions, downs

    def test_migration_graph_has_single_head(self):
        revisions, downs = self._parse_graph()
        heads = {rev: name for rev, name in revisions.items() if rev not in downs}
        assert len(heads) == 1, (
            f"Alembic graph must have exactly one head, found {len(heads)}: {heads}. "
            "Run `alembic merge -m merge <head1> <head2>` and commit the result."
        )

    def test_every_down_revision_exists(self):
        revisions, downs = self._parse_graph()
        dangling = downs - set(revisions) - {""}
        assert not dangling, (
            f"down_revision points at unknown revisions: {dangling}. "
            "A missing parent breaks `alembic upgrade head`."
        )

    def test_no_revision_cycle(self):
        import re

        versions_dir = BACKEND_ROOT / "alembic" / "versions"
        parent_of: dict[str, str | None] = {}
        for path in versions_dir.glob("*.py"):
            content = path.read_text()
            rev_match = re.search(
                r"^revision(?::\s*[^=]+)?\s*=\s*[\"']([^\"']+)[\"']", content, re.M
            )
            down_match = re.search(
                r"^down_revision(?::\s*[^=]+)?\s*=\s*(?:Union\[[^\]]+,\s*None,\s*|"
                r"Union\[[^\]]+,\s*)?[\"']([^\"']+)[\"']|"
                r"^down_revision(?::\s*[^=]+)?\s*=\s*(?:Union\[[^\]]+,\s*None\]|None)",
                content,
                re.M,
            )
            rev = rev_match.group(1)
            parent = down_match.group(1) if down_match and down_match.group(1) else None
            parent_of[rev] = parent

        for rev in parent_of:
            seen = {rev}
            current = parent_of[rev]
            while current is not None:
                assert current not in seen, (
                    f"Cycle detected in migration graph at revision {rev} "
                    f"via parent {current}"
                )
                seen.add(current)
                current = parent_of.get(current)

    def test_head_is_merge_of_rls_join_and_2fa(self):
        """The single alembic head must descend from the merge of the two
        previous heads (012_rls_join and 013_add_2fa) so that databases
        stamped at either branch upgrade correctly. Uses alembic's own
        ScriptDirectory instead of regex parsing of migration files."""
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        script = ScriptDirectory.from_config(Config(str(BACKEND_ROOT / "alembic.ini")))
        heads = script.get_heads()
        assert len(heads) == 1, f"expected a single alembic head, found {heads}"

        # Walk every ancestor of the head; the merge revision must appear
        # and must declare both branch revisions as parents.
        ancestors: set[str] = set()
        merge_rev = None
        for rev in script.walk_revisions():
            ancestors.add(rev.revision)
            downs = rev.down_revision
            parents = (
                {downs} if isinstance(downs, str) else set(downs or ())
            )
            if {"012_rls_join", "013_add_2fa"} <= parents:
                merge_rev = rev.revision
        assert merge_rev is not None, (
            "No revision merges both 012_rls_join and 013_add_2fa; "
            "databases stamped at either branch cannot upgrade to head"
        )
        assert merge_rev in ancestors

    @staticmethod
    def _head_parents(versions_dir) -> set[str]:
        import re

        downs: set[str] = set()
        for path in versions_dir.glob("*.py"):
            content = path.read_text()
            for m in re.finditer(
                r"^down_revision(?::\s*[^=]+)?\s*=\s*(?:Union\[[^\]]+,\s*None,\s*|"
                r"Union\[[^\]]+,\s*)?[(\[]?[\"']([^\"']+)[\"']",
                content,
                re.M,
            ):
                downs.add(m.group(1))
            for m in re.finditer(
                r"^down_revision(?::\s*[^=]+)?\s*=\s*[(\[]\s*[\"']([^\"']+)[\"']\s*,\s*"
                r"[\"']([^\"']+)[\"']\s*[\])]",
                content,
                re.M,
            ):
                downs.update(m.groups())
        return downs


# ---------------------------------------------------------------------------
# 7. Encryption keys: hard-fail in production, throw-away only in debug
# ---------------------------------------------------------------------------


class TestEncryptionKeyGuards:
    """LUCK_SETTINGS_ENCRYPTION_KEY / LUCK_PII_ENCRYPTION_KEY must never be
    silently regenerated outside debug mode — a per-process random key makes
    stored ciphertext undecryptable after restart or across workers."""

    def test_missing_settings_key_raises_when_debug_false(self, monkeypatch):
        pytest.importorskip("cryptography")
        monkeypatch.delenv("LUCK_SETTINGS_ENCRYPTION_KEY", raising=False)
        import apps.settings.service as svc

        monkeypatch.setattr(svc, "settings", type("S", (), {"debug": False})())
        monkeypatch.setattr(svc, "_settings_service", None, raising=False)
        with pytest.raises((RuntimeError, ValueError)) as excinfo:
            svc.get_settings_service()
        assert "LUCK_SETTINGS_ENCRYPTION_KEY" in str(excinfo.value)

    def test_missing_settings_key_generates_key_only_in_debug(self, monkeypatch):
        pytest.importorskip("cryptography")
        import os

        from cryptography.fernet import Fernet

        monkeypatch.delenv("LUCK_SETTINGS_ENCRYPTION_KEY", raising=False)
        import apps.settings.service as svc

        monkeypatch.setattr(svc, "settings", type("S", (), {"debug": True})())
        monkeypatch.setattr(svc, "_settings_service", None, raising=False)
        service = svc.get_settings_service()
        generated = os.environ["LUCK_SETTINGS_ENCRYPTION_KEY"]
        Fernet(generated.encode())  # must be a valid Fernet key
        assert service._fernet is not None

    def test_valid_settings_key_is_used(self, monkeypatch):
        pytest.importorskip("cryptography")
        from cryptography.fernet import Fernet

        key = Fernet.generate_key().decode()
        monkeypatch.setenv("LUCK_SETTINGS_ENCRYPTION_KEY", key)
        import apps.settings.service as svc

        monkeypatch.setattr(svc, "_settings_service", None, raising=False)
        service = svc.get_settings_service()
        token = service.encrypt("hello")
        assert service.decrypt(token) == "hello"

    def test_missing_pii_key_raises_when_debug_false(self, monkeypatch):
        pytest.importorskip("cryptography")
        import core.pii_encryption as pii

        monkeypatch.delenv("LUCK_PII_ENCRYPTION_KEY", raising=False)
        # Patch the effective Settings object: pydantic loads .env values into
        # Settings but not into os.environ.
        monkeypatch.setattr(
            pii.settings if hasattr(pii, "settings") else __import__("core.config", fromlist=["settings"]).settings,
            "debug",
            False,
            raising=False,
        )
        with pytest.raises((RuntimeError, ValueError)) as excinfo:
            pii.PIIEncryption()
        assert "LUCK_PII_ENCRYPTION_KEY" in str(excinfo.value)

    def test_missing_pii_key_generates_key_only_in_debug(self, monkeypatch):
        pytest.importorskip("cryptography")
        import os

        import core.config as cfg
        import core.pii_encryption as pii

        monkeypatch.delenv("LUCK_PII_ENCRYPTION_KEY", raising=False)
        monkeypatch.setattr(cfg.settings, "debug", True, raising=False)
        enc = pii.PIIEncryption()
        assert os.environ.get("LUCK_PII_ENCRYPTION_KEY")
        token = enc.encrypt("secret")
        assert enc.decrypt(token) == "secret"
