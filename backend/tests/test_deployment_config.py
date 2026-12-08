"""Tests for production deployment configuration consistency.

Verifies that the docker-compose files pass environment variables the
backend actually reads (LUCK_ prefix via pydantic-settings), that the
frontend API URL points at the real API prefix, and that production
secrets have no insecure defaults.
"""
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COMPOSE_PROD = REPO_ROOT / "docker-compose.prod.yml"
COMPOSE_LOCAL = REPO_ROOT / "docker-compose.local.yml"
COMPOSE_DEV = REPO_ROOT / "docker-compose.yml"


def _load_compose(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


class TestComposeEnvPrefix:
    """Backend reads only LUCK_* variables (Settings env_prefix='LUCK_').

    Compose files must not pass SMTP_*, STRIPE_* or other unprefixed
    names to the backend service — they are silently ignored.
    """

    def test_prod_backend_has_no_unprefixed_smtp_vars(self):
        compose = _load_compose(COMPOSE_PROD)
        backend_env = compose["services"]["backend"]["environment"]
        bad = [k for k in backend_env if not k.startswith("LUCK_")]
        assert not bad, (
            f"docker-compose.prod.yml backend receives unprefixed env vars "
            f"the backend never reads: {bad}"
        )

    def test_prod_backend_smtp_vars_are_luck_prefixed(self):
        compose = _load_compose(COMPOSE_PROD)
        backend_env = compose["services"]["backend"]["environment"]
        assert "LUCK_SMTP_HOST" in backend_env
        assert "LUCK_SMTP_PORT" in backend_env
        assert "LUCK_SMTP_USER" in backend_env
        assert "LUCK_SMTP_PASSWORD" in backend_env

    def test_local_backend_has_no_unprefixed_smtp_vars(self):
        compose = _load_compose(COMPOSE_LOCAL)
        backend_env = compose["services"]["backend"]["environment"]
        bad = [k for k in backend_env if not k.startswith("LUCK_")]
        assert not bad, (
            f"docker-compose.local.yml backend receives unprefixed env vars: {bad}"
        )

    def test_dev_backend_has_no_unprefixed_smtp_vars(self):
        compose = _load_compose(COMPOSE_DEV)
        backend_env = compose["services"]["backend"]["environment"]
        bad = [k for k in backend_env if not k.startswith("LUCK_")]
        assert not bad, (
            f"docker-compose.yml backend receives unprefixed env vars: {bad}"
        )

    def test_dev_backend_smtp_vars_are_luck_prefixed(self):
        compose = _load_compose(COMPOSE_DEV)
        backend_env = compose["services"]["backend"]["environment"]
        assert "LUCK_SMTP_HOST" in backend_env


class TestFrontendAPIURL:
    """The frontend must call the API at its real prefix (/api/v1)."""

    def test_prod_frontend_api_url_includes_api_prefix(self):
        compose = _load_compose(COMPOSE_PROD)
        frontend_env = compose["services"]["frontend"]["environment"]
        api_url = frontend_env["NEXT_PUBLIC_API_URL"]
        assert api_url.endswith("/api/v1"), (
            f"NEXT_PUBLIC_API_URL must end with /api/v1, got: {api_url}"
        )

    def test_local_frontend_api_url_includes_api_prefix(self):
        compose = _load_compose(COMPOSE_LOCAL)
        frontend_env = compose["services"]["frontend"]["environment"]
        api_url = frontend_env["NEXT_PUBLIC_API_URL"]
        assert api_url.endswith("/api/v1"), (
            f"NEXT_PUBLIC_API_URL must end with /api/v1, got: {api_url}"
        )


class TestNoInsecureProdDefaults:
    """Production compose must not fall back to default credentials."""

    def test_grafana_password_has_no_admin_default(self):
        compose = _load_compose(COMPOSE_PROD)
        grafana_env = compose["services"]["grafana"]["environment"]
        pw = grafana_env["GF_SECURITY_ADMIN_PASSWORD"]
        assert "admin" not in pw or "${GRAFANA_ADMIN_PASSWORD" not in pw, (
            "Grafana password must not default to 'admin' in production"
        )

    def test_no_default_postgres_password_in_prod(self):
        compose = _load_compose(COMPOSE_PROD)
        db_env = compose["services"]["db"]["environment"]
        pw = db_env["POSTGRES_PASSWORD"]
        assert pw == "${POSTGRES_PASSWORD}", (
            "POSTGRES_PASSWORD must be required (no default) in production"
        )