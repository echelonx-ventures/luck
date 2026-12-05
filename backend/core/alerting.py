"""Alerting rules and notification system (O6).

Provides:
- Alert rule definitions with conditions
- Multi-channel notifications (Slack, PagerDuty, email, webhook)
- Alert grouping and deduplication
- Severity levels and escalation
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    import httpx


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Alert Definitions
# ---------------------------------------------------------------------------

class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    """Alert status."""
    FIRING = "firing"
    RESOLVED = "resolved"
    ACKNOWLEDGED = "acknowledged"
    SUPPRESSED = "suppressed"


@dataclass
class Alert:
    """An alert instance."""
    name: str
    severity: AlertSeverity
    message: str
    source: str
    labels: dict[str, str] = field(default_factory=dict)
    annotations: dict[str, str] = field(default_factory=dict)
    status: AlertStatus = AlertStatus.FIRING
    starts_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ends_at: datetime | None = None
    fingerprint: str = ""

    def __post_init__(self):
        if not self.fingerprint:
            # Generate fingerprint for deduplication
            import hashlib
            fp_data = f"{self.name}:{self.source}:{json.dumps(self.labels, sort_keys=True)}"
            self.fingerprint = hashlib.md5(fp_data.encode()).hexdigest()[:16]


@dataclass
class AlertRule:
    """An alert rule definition."""
    name: str
    condition: Callable[[], bool]  # Function that returns True if alert should fire
    severity: AlertSeverity
    message_template: str
    labels: dict[str, str] = field(default_factory=dict)
    annotations: dict[str, str] = field(default_factory=dict)
    for_duration: timedelta = timedelta(minutes=5)  # How long condition must be true
    cooldown: timedelta = timedelta(minutes=15)  # Minimum time between alerts
    enabled: bool = True


# ---------------------------------------------------------------------------
# Notification Channels
# ---------------------------------------------------------------------------

class NotificationChannel(ABC):
    """Abstract base for notification channels."""

    @abstractmethod
    async def send(self, alert: Alert) -> bool:
        """Send notification for alert. Returns True if successful."""
        pass


class SlackChannel(NotificationChannel):
    """Slack webhook notification channel."""

    def __init__(self, webhook_url: str, channel: str | None = None, username: str = "Luck Alerts"):
        self.webhook_url = webhook_url
        self.channel = channel
        self.username = username

    async def send(self, alert: Alert) -> bool:
        try:
            import httpx

            color_map = {
                AlertSeverity.INFO: "#36a64f",
                AlertSeverity.WARNING: "#ff9900",
                AlertSeverity.CRITICAL: "#ff0000",
            }

            payload = {
                "username": self.username,
                "attachments": [{
                    "color": color_map.get(alert.severity, "#808080"),
                    "title": f"[{alert.severity.value.upper()}] {alert.name}",
                    "text": alert.message,
                    "fields": [
                        {"title": "Source", "value": alert.source, "short": True},
                        {"title": "Status", "value": alert.status.value, "short": True},
                        {"title": "Started", "value": alert.starts_at.isoformat(), "short": True},
                    ],
                    "footer": "Luck Platform",
                    "ts": int(alert.starts_at.timestamp()),
                }]
            }

            if self.channel:
                payload["channel"] = self.channel

            async with httpx.AsyncClient() as client:
                response = await client.post(self.webhook_url, json=payload, timeout=10)
                return response.status_code == 200

        except Exception as e:
            logger.error("Failed to send Slack alert: %s", e)
            return False


class PagerDutyChannel(NotificationChannel):
    """PagerDuty Events API v2 notification channel."""

    def __init__(self, integration_key: str, severity_map: dict[AlertSeverity, str] | None = None):
        self.integration_key = integration_key
        self.severity_map = severity_map or {
            AlertSeverity.INFO: "info",
            AlertSeverity.WARNING: "warning",
            AlertSeverity.CRITICAL: "critical",
        }

    async def send(self, alert: Alert) -> bool:
        try:
            import httpx

            event_action = "trigger" if alert.status == AlertStatus.FIRING else "resolve"

            payload = {
                "routing_key": self.integration_key,
                "event_action": event_action,
                "dedup_key": alert.fingerprint,
                "payload": {
                    "summary": alert.message,
                    "source": alert.source,
                    "severity": self.severity_map.get(alert.severity, "warning"),
                    "timestamp": alert.starts_at.isoformat(),
                    "custom_details": {
                        "labels": alert.labels,
                        "annotations": alert.annotations,
                    },
                },
            }

            if alert.status == AlertStatus.RESOLVED and alert.ends_at:
                payload["payload"]["resolved_at"] = alert.ends_at.isoformat()

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://events.pagerduty.com/v2/enqueue",
                    json=payload,
                    timeout=10,
                )
                return response.status_code == 202

        except Exception as e:
            logger.error("Failed to send PagerDuty alert: %s", e)
            return False


class EmailChannel(NotificationChannel):
    """Email notification channel (uses existing email service)."""

    def __init__(self, recipients: list[str], from_email: str = "alerts@luck.example.com"):
        self.recipients = recipients
        self.from_email = from_email

    async def send(self, alert: Alert) -> bool:
        try:
            # Use existing email service
            from apps.email.service import send_email

            subject = f"[{alert.severity.value.upper()}] {alert.name}"

            # Simple HTML template
            html = f"""
            <html>
            <body>
                <h2>{subject}</h2>
                <p><strong>Message:</strong> {alert.message}</p>
                <p><strong>Source:</strong> {alert.source}</p>
                <p><strong>Severity:</strong> {alert.severity.value}</p>
                <p><strong>Status:</strong> {alert.status.value}</p>
                <p><strong>Started:</strong> {alert.starts_at.isoformat()}</p>
                {f'<p><strong>Ended:</strong> {alert.ends_at.isoformat()}</p>' if alert.ends_at else ''}
                <hr>
                <h3>Labels</h3>
                <ul>
            """

            for k, v in alert.labels.items():
                html += f"<li><strong>{k}:</strong> {v}</li>"

            html += """
                </ul>
                <h3>Annotations</h3>
                <ul>
            """

            for k, v in alert.annotations.items():
                html += f"<li><strong>{k}:</strong> {v}</li>"

            html += """
                </ul>
            </body>
            </html>
            """

            await send_email(
                to=self.recipients,
                subject=subject,
                html_content=html,
                from_email=self.from_email,
            )
            return True

        except Exception as e:
            logger.error("Failed to send email alert: %s", e)
            return False


class WebhookChannel(NotificationChannel):
    """Generic webhook notification channel."""

    def __init__(self, url: str, headers: dict[str, str] | None = None, timeout: int = 10):
        self.url = url
        self.headers = headers or {"Content-Type": "application/json"}
        self.timeout = timeout

    async def send(self, alert: Alert) -> bool:
        try:
            import httpx

            payload = {
                "alert": {
                    "name": alert.name,
                    "severity": alert.severity.value,
                    "message": alert.message,
                    "source": alert.source,
                    "status": alert.status.value,
                    "starts_at": alert.starts_at.isoformat(),
                    "ends_at": alert.ends_at.isoformat() if alert.ends_at else None,
                    "labels": alert.labels,
                    "annotations": alert.annotations,
                    "fingerprint": alert.fingerprint,
                }
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.url,
                    json=payload,
                    headers=self.headers,
                    timeout=self.timeout,
                )
                return response.status_code < 400

        except Exception as e:
            logger.error("Failed to send webhook alert: %s", e)
            return False


# ---------------------------------------------------------------------------
# Alert Manager
# ---------------------------------------------------------------------------

class AlertManager:
    """Manages alert rules, evaluation, and notifications."""

    def __init__(self):
        self.rules: dict[str, AlertRule] = {}
        self.channels: list[NotificationChannel] = []
        self.active_alerts: dict[str, Alert] = {}  # fingerprint -> Alert
        self.last_fired: dict[str, datetime] = {}  # rule_name -> last_fired_time
        self._evaluation_task = None

    def add_rule(self, rule: AlertRule) -> None:
        """Add an alert rule."""
        self.rules[rule.name] = rule

    def remove_rule(self, name: str) -> None:
        """Remove an alert rule."""
        self.rules.pop(name, None)

    def add_channel(self, channel: NotificationChannel) -> None:
        """Add a notification channel."""
        self.channels.append(channel)

    async def evaluate_rules(self) -> list[Alert]:
        """Evaluate all rules and return newly fired alerts."""
        new_alerts = []

        for rule_name, rule in self.rules.items():
            if not rule.enabled:
                continue

            try:
                condition_met = rule.condition()
            except Exception as e:
                logger.error("Error evaluating rule %s: %s", rule_name, e)
                continue

            now = datetime.now(timezone.utc)
            last_fired = self.last_fired.get(rule_name)

            # Check cooldown
            if last_fired and (now - last_fired) < rule.cooldown:
                continue

            if condition_met:
                # Check if alert already active
                alert = Alert(
                    name=rule.name,
                    severity=rule.severity,
                    message=rule.message_template,
                    source="alert_manager",
                    labels=rule.labels.copy(),
                    annotations=rule.annotations.copy(),
                )

                fingerprint = alert.fingerprint

                if fingerprint not in self.active_alerts:
                    # New alert
                    self.active_alerts[fingerprint] = alert
                    self.last_fired[rule_name] = now
                    new_alerts.append(alert)
                    await self._notify(alert)

            else:
                # Condition not met - check if we should resolve existing alert
                fingerprint = self._get_fingerprint(rule)
                if fingerprint in self.active_alerts:
                    existing_alert = self.active_alerts[fingerprint]
                    existing_alert.status = AlertStatus.RESOLVED
                    existing_alert.ends_at = now
                    await self._notify(existing_alert)
                    del self.active_alerts[fingerprint]

        return new_alerts

    def _get_fingerprint(self, rule: AlertRule) -> str:
        """Generate fingerprint for a rule."""
        import hashlib
        fp_data = f"{rule.name}:alert_manager:{json.dumps(rule.labels, sort_keys=True)}"
        return hashlib.md5(fp_data.encode()).hexdigest()[:16]

    async def _notify(self, alert: Alert) -> None:
        """Send alert to all channels."""
        for channel in self.channels:
            try:
                success = await channel.send(alert)
                if not success:
                    logger.warning("Channel %s failed to send alert %s", type(channel).__name__, alert.name)
            except Exception as e:
                logger.error("Error sending alert via %s: %s", type(channel).__name__, e)

    async def acknowledge_alert(self, fingerprint: str) -> bool:
        """Acknowledge an active alert."""
        if fingerprint in self.active_alerts:
            self.active_alerts[fingerprint].status = AlertStatus.ACKNOWLEDGED
            return True
        return False

    async def suppress_alert(self, fingerprint: str) -> bool:
        """Suppress an active alert."""
        if fingerprint in self.active_alerts:
            self.active_alerts[fingerprint].status = AlertStatus.SUPPRESSED
            return True
        return False

    def get_active_alerts(self) -> list[Alert]:
        """Get all currently active alerts."""
        return list(self.active_alerts.values())


# ---------------------------------------------------------------------------
# Built-in Alert Rules
# ---------------------------------------------------------------------------

def create_default_rules(
    db_check_func: Callable[[], bool] | None = None,
    redis_check_func: Callable[[], bool] | None = None,
    disk_usage_func: Callable[[], float] | None = None,
    memory_usage_func: Callable[[], float] | None = None,
    cpu_usage_func: Callable[[], float] | None = None,
) -> list[AlertRule]:
    """Create default alert rules for the platform."""

    rules = []

    # Database connectivity
    if db_check_func:
        rules.append(AlertRule(
            name="database_down",
            condition=lambda: not db_check_func(),
            severity=AlertSeverity.CRITICAL,
            message_template="Database connectivity check failed",
            labels={"component": "database", "type": "connectivity"},
            annotations={"runbook": "Check database server status and connection pool"},
            for_duration=timedelta(minutes=2),
            cooldown=timedelta(minutes=10),
        ))

    # Redis connectivity
    if redis_check_func:
        rules.append(AlertRule(
            name="redis_down",
            condition=lambda: not redis_check_func(),
            severity=AlertSeverity.CRITICAL,
            message_template="Redis connectivity check failed",
            labels={"component": "redis", "type": "connectivity"},
            annotations={"runbook": "Check Redis server status"},
            for_duration=timedelta(minutes=2),
            cooldown=timedelta(minutes=10),
        ))

    # Disk usage
    if disk_usage_func:
        rules.append(AlertRule(
            name="high_disk_usage",
            condition=lambda: disk_usage_func() > 85,
            severity=AlertSeverity.WARNING,
            message_template="Disk usage is above 85%",
            labels={"component": "disk", "type": "capacity"},
            annotations={"runbook": "Clean up old logs, rotate logs, or expand disk"},
            for_duration=timedelta(minutes=5),
            cooldown=timedelta(hours=1),
        ))

        rules.append(AlertRule(
            name="critical_disk_usage",
            condition=lambda: disk_usage_func() > 95,
            severity=AlertSeverity.CRITICAL,
            message_template="Disk usage is above 95% - immediate action required",
            labels={"component": "disk", "type": "capacity"},
            annotations={"runbook": "Emergency cleanup required"},
            for_duration=timedelta(minutes=1),
            cooldown=timedelta(minutes=30),
        ))

    # Memory usage
    if memory_usage_func:
        rules.append(AlertRule(
            name="high_memory_usage",
            condition=lambda: memory_usage_func() > 85,
            severity=AlertSeverity.WARNING,
            message_template="Memory usage is above 85%",
            labels={"component": "memory", "type": "capacity"},
            annotations={"runbook": "Check for memory leaks, consider scaling"},
            for_duration=timedelta(minutes=5),
            cooldown=timedelta(hours=1),
        ))

    # CPU usage
    if cpu_usage_func:
        rules.append(AlertRule(
            name="high_cpu_usage",
            condition=lambda: cpu_usage_func() > 85,
            severity=AlertSeverity.WARNING,
            message_template="CPU usage is above 85%",
            labels={"component": "cpu", "type": "capacity"},
            annotations={"runbook": "Check for runaway processes, consider scaling"},
            for_duration=timedelta(minutes=10),
            cooldown=timedelta(hours=1),
        ))

    return rules


# ---------------------------------------------------------------------------
# Global Alert Manager Instance
# ---------------------------------------------------------------------------

_alert_manager: AlertManager | None = None


def get_alert_manager() -> AlertManager:
    """Get global alert manager instance."""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager


def init_alerting(
    slack_webhook: str | None = None,
    pagerduty_key: str | None = None,
    email_recipients: list[str] | None = None,
    webhook_url: str | None = None,
    custom_rules: list[AlertRule] | None = None,
    db_check_func: Callable[[], bool] | None = None,
    redis_check_func: Callable[[], bool] | None = None,
    disk_usage_func: Callable[[], float] | None = None,
    memory_usage_func: Callable[[], float] | None = None,
    cpu_usage_func: Callable[[], float] | None = None,
) -> AlertManager:
    """Initialize alerting with channels and default rules."""
    manager = get_alert_manager()

    # Add channels
    if slack_webhook:
        manager.add_channel(SlackChannel(slack_webhook))

    if pagerduty_key:
        manager.add_channel(PagerDutyChannel(pagerduty_key))

    if email_recipients:
        manager.add_channel(EmailChannel(email_recipients))

    if webhook_url:
        manager.add_channel(WebhookChannel(webhook_url))

    # Add custom rules
    if custom_rules:
        for rule in custom_rules:
            manager.add_rule(rule)

    # Add default rules
    default_rules = create_default_rules(
        db_check_func=db_check_func,
        redis_check_func=redis_check_func,
        disk_usage_func=disk_usage_func,
        memory_usage_func=memory_usage_func,
        cpu_usage_func=cpu_usage_func,
    )
    for rule in default_rules:
        manager.add_rule(rule)

    return manager


# ---------------------------------------------------------------------------
# Periodic Evaluation
# ---------------------------------------------------------------------------

async def start_alert_evaluation(interval_seconds: int = 60) -> None:
    """Start periodic alert evaluation task."""
    import asyncio

    manager = get_alert_manager()

    async def _evaluate_loop():
        while True:
            try:
                await manager.evaluate_rules()
            except Exception as e:
                logger.error("Error in alert evaluation loop: %s", e)
            await asyncio.sleep(interval_seconds)

    # This would be started in the application lifespan
    # For now, just return the coroutine
    return _evaluate_loop()


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

__all__ = [
    "AlertSeverity",
    "AlertStatus",
    "Alert",
    "AlertRule",
    "NotificationChannel",
    "SlackChannel",
    "PagerDutyChannel",
    "EmailChannel",
    "WebhookChannel",
    "AlertManager",
    "get_alert_manager",
    "init_alerting",
    "create_default_rules",
    "start_alert_evaluation",
]