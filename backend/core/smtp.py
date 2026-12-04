"""Async SMTP transport for sending emails.

The transport can be initialised with either a ``Settings`` object (env-var
backed) or a ``dict`` with field names (from DB provider config).  When a
dict is passed, the recognised keys are:

* ``host`` / ``MAIL_HOST``
* ``port`` / ``MAIL_PORT``
* ``username`` / ``MAIL_USER``
* ``password`` / ``MAIL_PASSWORD``
* ``from_email`` / ``MAIL_FROM``
* ``use_tls`` / ``MAIL_TLS``
* ``use_ssl`` / ``MAIL_SSL``
* ``timeout`` / ``MAIL_TIMEOUT``
"""

import asyncio
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Optional

import aiosmtplib

from core.config import Settings

logger = logging.getLogger(__name__)


def _get_val(data: Any, *keys: str, default: Any = None) -> Any:
    """Get value from a dict-like or attribute-like object via one of several keys."""
    for key in keys:
        if isinstance(data, dict):
            if key in data:
                return data[key]
            upper = key.upper()
            if upper in data:
                return data[upper]
        else:
            val = getattr(data, key, None)
            if val is not None:
                return val
            val = getattr(data, key.upper(), None)
            if val is not None:
                return val
    return default


class SMTPTransport:
    """Thin async wrapper around aiosmtplib for sending email.

    Accepts either a ``Settings`` object (env-var backed) or a ``dict`` (DB provider config).
    """

    def __init__(self, settings: Settings | dict[str, Any]):
        self.host = _get_val(settings, "smtp_host", "host", "MAIL_HOST", default="")
        self.port = int(_get_val(settings, "smtp_port", "port", "MAIL_PORT", default=587))
        self.user = _get_val(settings, "smtp_user", "username", "MAIL_USER", default="")
        self.password = _get_val(settings, "smtp_password", "password", "MAIL_PASSWORD", default="")
        self.from_email = _get_val(settings, "from_email", "from_email", "MAIL_FROM", default="")
        self.use_tls = _get_val(settings, "use_tls", "MAIL_TLS", "smtp_tls", default=True)
        self.use_ssl = _get_val(settings, "use_ssl", "MAIL_SSL", "smtp_ssl", default=False)
        self.timeout = int(_get_val(settings, "timeout", "MAIL_TIMEOUT", default=30))

    async def send(
        self,
        to: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> bool:
        """Send an email.  Returns True on success, False on failure."""

        if not self.host:
            logger.warning("SMTP not configured; email not sent: %s", subject)
            return False

        msg = MIMEMultipart("alternative")
        msg["From"] = self.from_email
        msg["To"] = to
        msg["Subject"] = subject

        # Plain-text fallback: strip HTML tags
        if text_body is None:
            plain = html_body
            for tag in ("<br>", "<br/>", "<br />"):
                plain = plain.replace(tag, "\n")
            import re

            plain = re.sub(r"<[^>]+>", "", plain)
            plain = "\n".join(line.strip() for line in plain.splitlines() if line.strip())
            text_body = plain

        msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        try:
            server_kwargs: dict = {
                "hostname": self.host,
                "port": self.port,
            }
            if self.user and self.password:
                server_kwargs.update({"username": self.user, "password": self.password})

            await aiosmtplib.send(msg, **server_kwargs)

            logger.info("Email sent to %s: %s", to, subject)
            return True
        except Exception as exc:
            logger.error("Failed to send email to %s: %s", to, exc)
            return False
