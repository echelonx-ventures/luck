"""Provider definitions for supported integrations.

Each provider defines its required and optional fields so the UI can
dynamically render configuration forms.  At runtime the backend reads
saved values from ``PlatformSetting`` entries (one per field) with key
pattern ``{provider_key}.{field_name}``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SettingField:
    """A single setting field for a provider."""

    name: str
    label: str
    field_type: str = "text"  # text | password | number | boolean | textarea | select
    required: bool = True
    default: str | int | bool = ""
    help_text: str = ""
    choices: list[str] = field(default_factory=list)  # for select fields
    masked: bool = False  # never send full value back to UI (e.g. API keys)


# ---------------------------------------------------------------------------
# Provider definitions
# ---------------------------------------------------------------------------

PROVIDERS: dict[str, dict[str, Any]] = {
    "smtp_sendmail": {
        "key": "smtp_sendmail",
        "name": "SMTP (SendMail)",
        "category": "email",
        "icon": "📧",
        "description": "Send emails via any SMTP server (Gmail, Outlook, custom).",
        "fields": [
            SettingField("host", "SMTP Host", "text", True, "", "e.g. smtp.gmail.com"),
            SettingField("port", "SMTP Port", "number", True, 587, "Usually 587 (TLS) or 465 (SSL)"),
            SettingField("username", "SMTP Username", "text", True, "", "Full email address for authentication"),
            SettingField("password", "SMTP Password", "password", True, "", "App password or SMTP password", masked=True),
            SettingField("use_tls", "Use TLS", "boolean", True, True, "Enable STARTTLS"),
            SettingField("use_ssl", "Use SSL", "boolean", True, False, "Use implicit SSL (port 465)"),
            SettingField("from_email", "From Email", "text", True, "", "Sender email address"),
            SettingField("from_name", "From Name", "text", False, "Luck", "Display name in From field"),
            SettingField("timeout", "Connection Timeout (s)", "number", False, 30, "SMTP connection timeout in seconds"),
        ],
    },
    "smtp_sendgrid": {
        "key": "smtp_sendgrid",
        "name": "SendGrid",
        "category": "email",
        "icon": "📧",
        "description": "Send emails via SendGrid using SMTP relay.",
        "fields": [
            SettingField("host", "SMTP Host", "text", True, "smtp.sendgrid.net"),
            SettingField("port", "SMTP Port", "number", True, 587),
            SettingField("username", "SMTP Username", "text", True, "apikey"),
            SettingField("password", "SendGrid API Key", "password", True, "", "Your SendGrid API key", masked=True),
            SettingField("use_tls", "Use TLS", "boolean", True, True),
            SettingField("from_email", "From Email", "text", True, "", "Verified sender in SendGrid"),
            SettingField("from_name", "From Name", "text", False, "Luck"),
        ],
    },
    "smtp_mailgun": {
        "key": "smtp_mailgun",
        "name": "Mailgun",
        "category": "email",
        "icon": "📧",
        "description": "Send emails via Mailgun SMTP relay.",
        "fields": [
            SettingField("host", "SMTP Host", "text", True, "smtp.mailgun.org"),
            SettingField("port", "SMTP Port", "number", True, 587),
            SettingField("username", "SMTP Username", "text", True, "", "Mailgun SMTP login"),
            SettingField("password", "SMTP Password", "password", True, "", "Mailgun SMTP password", masked=True),
            SettingField("use_tls", "Use TLS", "boolean", True, True),
            SettingField("from_email", "From Email", "text", True, "", "Verified sender domain"),
            SettingField("from_name", "From Name", "text", False, "Luck"),
        ],
    },
    "stripe": {
        "key": "stripe",
        "name": "Stripe",
        "category": "payments",
        "icon": "💳",
        "description": "Accept payments via Stripe.",
        "fields": [
            SettingField("api_key", "Stripe API Key (Secret)", "password", True, "", "sk_live_... or sk_test_...", masked=True),
            SettingField("publishable_key", "Publishable Key", "text", True, "", "pk_live_... or pk_test_..."),
            SettingField("webhook_secret", "Webhook Secret", "password", True, "", "whsec_...", masked=True),
            SettingField("currency", "Currency", "text", True, "usd", "ISO 4217 currency code"),
            SettingField("tax_rate", "Default Tax Rate (%)", "number", False, 0, "Percentage, e.g. 18 for 18%"),
        ],
    },
    "resend": {
        "key": "resend",
        "name": "Resend",
        "category": "email",
        "icon": "📧",
        "description": "Send emails via Resend API.",
        "fields": [
            SettingField("api_key", "Resend API Key", "password", True, "", "re_...", masked=True),
            SettingField("from_email", "From Email", "text", True, "", "Verified sender in Resend"),
            SettingField("from_name", "From Name", "text", False, "Luck"),
        ],
    },
    "fcm": {
        "key": "fcm",
        "name": "Firebase Cloud Messaging",
        "category": "push",
        "icon": "📱",
        "description": "Send push notifications to Android and Web via FCM.",
        "fields": [
            SettingField("server_key", "FCM Server Key", "password", True, "", "Legacy server key from Firebase Console (Cloud Messaging tab)", masked=True),
            SettingField("sender_id", "Sender ID", "text", False, "", "Optional: Firebase project sender ID"),
        ],
    },
    "apns": {
        "key": "apns",
        "name": "Apple Push Notification Service",
        "category": "push",
        "icon": "🍎",
        "description": "Send push notifications to iOS via APNs.",
        "fields": [
            SettingField("key_id", "Key ID", "text", True, "", "APNs Auth Key ID from Apple Developer Console"),
            SettingField("team_id", "Team ID", "text", True, "", "Apple Developer Team ID"),
            SettingField("bundle_id", "Bundle ID", "text", True, "", "iOS App Bundle Identifier (e.g., com.luck.app)"),
            SettingField("private_key", "Private Key (P8)", "textarea", True, "", "Contents of .p8 file from Apple Developer Console", masked=True),
            SettingField("use_sandbox", "Use Sandbox", "boolean", True, True, "Use APNs sandbox environment (development)"),
        ],
    },
    "webhooks": {
        "key": "webhooks",
        "name": "Outbound Webhooks",
        "category": "webhooks",
        "icon": "🔗",
        "description": "Configure outbound webhook delivery with retry and signature verification.",
        "fields": [
            SettingField("default_timeout", "Default Timeout (s)", "number", False, 30, "Default request timeout for webhook delivery"),
            SettingField("default_max_retries", "Default Max Retries", "number", False, 5, "Default maximum retry attempts"),
            SettingField("default_retry_delay", "Default Retry Delay Base (s)", "number", False, 60, "Base delay for exponential backoff"),
        ],
    },
}


def get_provider(provider_key: str) -> dict[str, Any] | None:
    """Return provider definition or None."""
    return PROVIDERS.get(provider_key)


def get_providers_by_category(category: str | None = None) -> list[dict[str, Any]]:
    """Return all providers, optionally filtered by category."""
    if category:
        return [p for p in PROVIDERS.values() if p["category"] == category]
    return list(PROVIDERS.values())


def get_categories() -> list[str]:
    """Return unique provider categories."""
    return list(dict.fromkeys(p["category"] for p in PROVIDERS.values()))


def setting_key(provider_key: str, field_name: str) -> str:
    """Build the PlatformSetting key for a provider field."""
    return f"provider.{provider_key}.{field_name}"
