"""Email service for the Luck platform.

Renders HTML templates with ``{{variable}}`` placeholders and sends them
through the async SMTP transport.
"""

from __future__ import annotations

import re
import logging
from pathlib import Path
from typing import Any

from core.config import Settings
from core.smtp import SMTPTransport

from .schemas import EmailMessage, EmailResult

logger = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).parent / "templates"


class EmailService:
    """Render and send transactional emails.

    When ``db`` is provided the service will attempt to load the active
    email-provider configuration from ``PlatformSetting`` rows, falling back
    to the ``Settings`` object (env vars) when no DB config exists.
    """

    def __init__(self, settings: Settings | None = None, db: Any | None = None):
        self.settings = settings or Settings()
        self.db = db
        self._provider_config: dict | None = None
        self._transport: SMTPTransport | None = None
        self._transport_ready: bool = False

    async def _ensure_transport(self) -> SMTPTransport:
        """Initialise transport from DB provider config or env fallback."""
        if self._transport_ready and self._transport is not None:
            return self._transport

        db_config = await self._load_db_provider_config_async()
        config = db_config or self.settings
        self._transport = SMTPTransport(config)
        self._transport_ready = True
        return self._transport

    async def _load_db_provider_config_async(self) -> dict | None:
        """Load active email provider config from PlatformSetting rows."""
        if not self.db:
            return None
        if self._provider_config:
            return self._provider_config

        try:
            from apps.settings.service import settings_service
            from apps.settings.providers import get_providers_by_category, setting_key

            email_providers = get_providers_by_category("email")
            cfg: dict[str, str] = {}
            active_found = False

            for prov in email_providers:
                active_key = setting_key(prov["key"], "__active__")
                active_setting = await settings_service.get_setting(active_key, self.db)
                if active_setting and active_setting.value == "true":
                    active_found = True
                    for field_def in prov["fields"]:
                        fk = setting_key(prov["key"], field_def.name)
                        s = await settings_service.get_setting(fk, self.db)
                        if s:
                            val = s.decrypted_value
                            cfg[field_def.name] = val
                    break

            if active_found:
                self._provider_config = cfg
                return cfg
        except Exception:
            logger.debug("Could not load email provider config from DB", exc_info=True)
        return None

    # ------------------------------------------------------------------
    # Template helpers
    # ------------------------------------------------------------------

    def load_template(self, name: str) -> str:
        """Read an HTML template file and return its contents."""
        template_path = TEMPLATE_DIR / f"{name}.html"
        if not template_path.exists():
            raise FileNotFoundError(f"Email template not found: {template_path}")
        return template_path.read_text(encoding="utf-8")

    def render_template(self, name: str, context: dict[str, Any]) -> str:
        """Load a template and substitute ``{{key}}`` placeholders."""
        html = self.load_template(name)
        for key, value in context.items():
            html = html.replace(f"{{{{{key}}}}}", str(value))
        return html

    # ------------------------------------------------------------------
    # Pre-built senders
    # ------------------------------------------------------------------

    async def send_welcome(
        self,
        to: str,
        name: str,
        app_url: str = "https://app.luck.example.com",
    ) -> EmailResult:
        """Send a welcome email to a new user."""
        html = self.render_template(
            "welcome",
            {"name": name, "app_url": app_url},
        )
        transport = await self._ensure_transport()
        sent = await transport.send(to, "Welcome to Luck!", html)
        return EmailResult(sent=sent, to=to, subject="Welcome to Luck!")

    async def send_password_reset(
        self,
        to: str,
        name: str,
        reset_token: str,
        base_url: str = "https://app.luck.example.com",
    ) -> EmailResult:
        """Send a password-reset email with a one-time link."""
        reset_url = f"{base_url}/auth/reset-password?token={reset_token}"
        html = self.render_template(
            "password_reset",
            {"name": name, "reset_url": reset_url},
        )
        transport = await self._ensure_transport()
        sent = await transport.send(to, "Reset Your Luck Password", html)
        return EmailResult(sent=sent, to=to, subject="Reset Your Luck Password")

    async def send_chart_ready(
        self,
        to: str,
        name: str,
        chart_name: str,
        chart_url: str,
    ) -> EmailResult:
        """Notify a user that their birth chart is ready to view."""
        html = self.render_template(
            "chart_ready",
            {"name": name, "chart_name": chart_name, "chart_url": chart_url},
        )
        subject = f'Your Birth Chart "{chart_name}" is Ready'
        transport = await self._ensure_transport()
        sent = await transport.send(to, subject, html)
        return EmailResult(sent=sent, to=to, subject=subject)

    # ------------------------------------------------------------------
    # Generic send
    # ------------------------------------------------------------------

    async def send(self, msg: EmailMessage) -> EmailResult:
        """Render a named template with the given context and send it."""
        html = self.render_template(msg.template, msg.context)
        transport = await self._ensure_transport()
        sent = await transport.send(msg.to, msg.subject, html)
        return EmailResult(sent=sent, to=msg.to, subject=msg.subject)