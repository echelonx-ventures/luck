"""Application configuration via environment variables."""

from typing import Annotated

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Root settings — reads all LUCK_* env vars via prefix."""

    model_config = SettingsConfigDict(
        env_file=(".env",),
        env_file_encoding="utf-8",
        env_prefix="LUCK_",
        extra="ignore",
    )

    # App
    app_name: str = "Luck Platform"
    app_version: str = "0.0.0"
    debug: bool = False
    app_port: int = 8000
    app_host: str = "0.0.0.0"

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/luck_dev"
    pool_size: int = 5
    max_overflow: int = 10

    # Cache
    # Rate limiting: fail closed (refuse) when Redis is down instead of
    # failing open (allow). Production default: True — brute-force protection
    # on pre-auth routes must never silently disappear during a Redis outage.
    # The test rig (tests/conftest.py) sets this to false because the unit
    # tests run without a Redis server.
    rate_limiter_fail_closed_on_outage: bool = True

    redis_url: str = "redis://localhost:6379/0"
    cache_ttl: int = 300

    # Redis HA (C4) - Sentinel/Cluster
    redis_sentinel_hosts: str = ""  # Comma-separated "host:port,host:port"
    redis_sentinel_service: str = "mymaster"
    redis_cluster_nodes: str = ""  # Comma-separated "host:port,host:port"
    redis_max_connections: int = 20

    # JWT
    jwt_secret: Annotated[str, Field(min_length=32)]  # Required: set via LUCK_JWT_SECRET env var (64+ chars for production)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 30
    jwt_refresh_expire_minutes: int = 10080  # 7 days
    jwt_secret_rotation_enabled: bool = False
    jwt_previous_secrets: str = ""  # Comma-separated list of previous secrets for rotation

    # API
    api_prefix: str = "/api/v1"
    rate_limit_per_minute: int = 60

    # CORS (stored as comma-separated string, parsed into list)
    cors_origins_str: str = "http://localhost:3000"

    # Email
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    from_email: str = "noreply@luck.example.com"

    # Astrology
    ephemeris_precision: float = 0.01
    default_ayanamsa: str = "lahiri"
    default_house_system: str = "placidus"

    # Multi-tenant
    default_tenant_slug: str = "default"
    enforce_tenant_isolation: bool = True

    # Password policy
    password_min_length: int = 12
    password_require_uppercase: bool = True
    password_require_lowercase: bool = True
    password_require_digit: bool = True
    password_require_special: bool = True
    password_check_breaches: bool = True
    password_max_age_days: int = 90  # For future password rotation

    # i18n
    default_locale: str = "en"
    supported_locales_str: str = "en,sa,hi,te,ta,kn,ml"

    # AI / LLM (OpenAI-compatible endpoint, e.g. llama.cpp / ollama / vLLM server)
    llm_api_url: str = ""  # e.g. http://localhost:11434/v1 — empty disables real LLM calls
    llm_api_key: str = ""
    llm_model: str = ""  # model name sent to the server; defaults to the requested model id
    llm_timeout_seconds: int = 60

    # Payment (billing uses server-redirect only; no publishable key exposed to frontend)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # Push Notifications - FCM
    fcm_server_key: str = ""
    fcm_sender_id: str = ""

    # Push Notifications - APNs
    apns_key_id: str = ""
    apns_team_id: str = ""
    apns_bundle_id: str = ""
    apns_private_key: str = ""
    apns_use_sandbox: bool = True

    # Sentry
    sentry_dsn: str = ""
    sentry_sample_rate: float = 1.0
    sentry_traces_sample_rate: float = 0.1
    sentry_profiles_sample_rate: float = 0.1
    sentry_enable_tracing: bool = True
    sentry_debug: bool = False

    # Alerting
    slack_webhook_url: str = ""
    pagerduty_integration_key: str = ""
    alert_email_recipients_str: str = ""
    alert_webhook_url: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [v.strip() for v in self.cors_origins_str.split(",") if v.strip()]

    @property
    def supported_locales(self) -> list[str]:
        return [v.strip() for v in self.supported_locales_str.split(",") if v.strip()]

    @property
    def alert_email_recipients(self) -> list[str]:
        return [v.strip() for v in self.alert_email_recipients_str.split(",") if v.strip()]


settings = Settings()
