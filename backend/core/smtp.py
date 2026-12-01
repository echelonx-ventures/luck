"""Async SMTP transport for sending emails."""

import asyncio
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

import aiosmtplib

from core.config import Settings

logger = logging.getLogger(__name__)


class SMTPTransport:
    """Thin async wrapper around aiosmtplib for sending email."""

    def __init__(self, settings: Settings):
        self.host = settings.smtp_host
        self.port = settings.smtp_port
        self.user = settings.smtp_user
        self.password = settings.smtp_password
        self.from_email = settings.from_email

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
