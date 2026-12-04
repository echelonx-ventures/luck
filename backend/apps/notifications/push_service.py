"""Push notification service for FCM and APNs."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from core.config import Settings
from .push_models import DevicePlatform, DeviceToken

logger = logging.getLogger(__name__)


@dataclass
class PushMessage:
    """Push notification message."""
    title: str
    body: str
    data: dict[str, str] | None = None
    image_url: str | None = None
    sound: str | None = None
    badge: int | None = None
    click_action: str | None = None


@dataclass
class PushResult:
    """Result of sending a push notification."""
    success: bool
    token: str
    error: str | None = None
    message_id: str | None = None


class PushProvider(ABC):
    """Abstract base class for push providers."""

    @abstractmethod
    async def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        """Send push notification to multiple tokens."""
        pass

    @abstractmethod
    async def send_to_token(self, token: str, message: PushMessage) -> PushResult:
        """Send push notification to a single token."""
        pass


class FCMProvider(PushProvider):
    """Firebase Cloud Messaging provider for Android and Web."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._client: httpx.AsyncClient | None = None
        self._server_key: str | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Initialize HTTP client and load server key."""
        if self._client is not None:
            return self._client

        # Load FCM server key from settings
        if self.settings.fcm_server_key:
            self._server_key = self.settings.fcm_server_key

        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"key={self._server_key}" if self._server_key else "",
            },
        )
        return self._client

    async def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        """Send to multiple tokens via FCM multicast."""
        if not tokens:
            return []

        client = await self._ensure_client()
        if not self._server_key:
            logger.warning("FCM server key not configured")
            return [PushResult(success=False, token=t, error="FCM not configured") for t in tokens]

        fcm_message = self._build_fcm_message(tokens, message)
        results = []

        try:
            response = await client.post(
                "https://fcm.googleapis.com/fcm/send",
                json=fcm_message,
            )
            response_data = response.json()

            if response.is_success:
                # Parse multicast response
                for i, result in enumerate(response_data.get("results", [])):
                    token = tokens[i]
                    if "message_id" in result:
                        results.append(PushResult(
                            success=True,
                            token=token,
                            message_id=result["message_id"],
                        ))
                        # Handle canonical registration ID (token update)
                        if "registration_id" in result:
                            logger.info(f"FCM canonical ID for token {token[:20]}...")
                    else:
                        error = result.get("error", "Unknown error")
                        results.append(PushResult(success=False, token=token, error=error))
            else:
                error = response_data.get("error", "FCM request failed")
                logger.error(f"FCM multicast failed: {error}")
                results = [PushResult(success=False, token=t, error=error) for t in tokens]

        except Exception as e:
            logger.exception("FCM send error")
            results = [PushResult(success=False, token=t, error=str(e)) for t in tokens]

        return results

    async def send_to_token(self, token: str, message: PushMessage) -> PushResult:
        """Send to single token via FCM."""
        results = await self.send([token], message)
        return results[0] if results else PushResult(success=False, token=token, error="No result")

    def _build_fcm_message(self, tokens: list[str], message: PushMessage) -> dict[str, Any]:
        """Build FCM message payload."""
        if len(tokens) == 1:
            return self._build_single_message(tokens[0], message)
        return self._build_multicast_message(tokens, message)

    def _build_single_message(self, token: str, message: PushMessage) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "to": token,
            "notification": {
                "title": message.title,
                "body": message.body,
            },
            "data": message.data or {},
        }
        if message.image_url:
            payload["notification"]["image"] = message.image_url
        if message.sound:
            payload["notification"]["sound"] = message.sound
        if message.click_action:
            payload["notification"]["click_action"] = message.click_action
        return payload

    def _build_multicast_message(self, tokens: list[str], message: PushMessage) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "registration_ids": tokens,
            "notification": {
                "title": message.title,
                "body": message.body,
            },
            "data": message.data or {},
        }
        if message.image_url:
            payload["notification"]["image"] = message.image_url
        if message.sound:
            payload["notification"]["sound"] = message.sound
        if message.click_action:
            payload["notification"]["click_action"] = message.click_action
        return payload

    async def close(self):
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None


class APNsProvider(PushProvider):
    """Apple Push Notification service provider for iOS."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self._client: httpx.AsyncClient | None = None
        self._auth_token: str | None = None
        self._token_expiry: float = 0

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Initialize HTTP/2 client for APNs."""
        if self._client is not None:
            return self._client

        # Load APNs credentials from settings
        self._key_id = self.settings.apns_key_id
        self._team_id = self.settings.apns_team_id
        self._bundle_id = self.settings.apns_bundle_id
        self._private_key_pem = self.settings.apns_private_key

        if not all([self._key_id, self._team_id, self._bundle_id, self._private_key_pem]):
            logger.warning("APNs credentials not fully configured")
            return httpx.AsyncClient()  # Return dummy client

        # Parse private key
        try:
            self._private_key = serialization.load_pem_private_key(
                self._private_key_pem.encode(),
                password=None,
            )
        except Exception as e:
            logger.error(f"Failed to parse APNs private key: {e}")
            self._private_key = None

        # Determine APNs endpoint (sandbox vs production)
        use_sandbox = self.settings.apns_use_sandbox if hasattr(self.settings, 'apns_use_sandbox') else True
        base_url = "https://api.sandbox.push.apple.com" if use_sandbox else "https://api.push.apple.com"

        self._client = httpx.AsyncClient(
            http2=True,
            base_url=base_url,
            timeout=httpx.Timeout(30.0),
        )
        return self._client

    def _generate_jwt(self) -> str | None:
        """Generate JWT for APNs authentication."""
        import time
        import jwt

        if not self._private_key:
            return None

        now = int(time.time())
        payload = {
            "iss": self._team_id,
            "iat": now,
        }
        headers = {
            "alg": "ES256",
            "kid": self._key_id,
        }
        return jwt.encode(payload, self._private_key, algorithm="ES256", headers=headers)

    async def _get_auth_header(self) -> dict[str, str]:
        """Get authorization header with JWT."""
        token = self._generate_jwt()
        if token:
            return {"authorization": f"bearer {token}"}
        return {}

    async def send(self, tokens: list[str], message: PushMessage) -> list[PushResult]:
        """Send to multiple tokens via APNs (sequential for HTTP/2)."""
        if not tokens:
            return []

        client = await self._ensure_client()
        if not self._private_key:
            logger.warning("APNs not configured")
            return [PushResult(success=False, token=t, error="APNs not configured") for t in tokens]

        results = []
        auth_header = await self._get_auth_header()

        for token in tokens:
            result = await self._send_single(client, token, message, auth_header)
            results.append(result)

        return results

    async def send_to_token(self, token: str, message: PushMessage) -> PushResult:
        """Send to single token via APNs."""
        results = await self.send([token], message)
        return results[0] if results else PushResult(success=False, token=token, error="No result")

    async def _send_single(
        self,
        client: httpx.AsyncClient,
        token: str,
        message: PushMessage,
        auth_header: dict[str, str],
    ) -> PushResult:
        """Send single push notification via APNs."""
        aps: dict[str, Any] = {
            "alert": {
                "title": message.title,
                "body": message.body,
            },
        }

        if message.sound:
            aps["sound"] = message.sound
        if message.badge is not None:
            aps["badge"] = message.badge
        if message.data:
            aps["custom"] = message.data

        payload = {"aps": aps}
        if message.click_action:
            payload["click_action"] = message.click_action

        url = f"/3/device/{token}"
        headers = {
            **auth_header,
            "apns-topic": self._bundle_id,
            "apns-push-type": "alert",
            "apns-priority": "10",
        }

        try:
            response = await client.post(
                url,
                json=payload,
                headers=headers,
            )

            if response.is_success:
                return PushResult(success=True, token=token, message_id=response.headers.get("apns-id"))

            # Handle APNs errors
            error_data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
            reason = error_data.get("reason", f"HTTP {response.status_code}")
            logger.warning(f"APNs error for token {token[:20]}...: {reason}")

            # Some errors indicate invalid token - caller should handle cleanup
            return PushResult(success=False, token=token, error=reason)

        except Exception as e:
            logger.exception(f"APNs send error for token {token[:20]}...")
            return PushResult(success=False, token=token, error=str(e))

    async def close(self):
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None


class PushNotificationService:
    """Main push notification service coordinating FCM and APNs."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.fcm = FCMProvider(settings)
        self.apns = APNsProvider(settings)

    def _get_provider(self, platform: DevicePlatform) -> PushProvider:
        """Get appropriate provider for platform."""
        if platform == DevicePlatform.ios:
            return self.apns
        return self.fcm  # Android and Web use FCM

    async def send_to_user(
        self,
        device_tokens: list[DeviceToken],
        message: PushMessage,
    ) -> list[PushResult]:
        """Send push notification to user's devices."""
        if not device_tokens:
            return []

        # Group tokens by platform
        fcm_tokens = [dt.token for dt in device_tokens if dt.platform != DevicePlatform.ios]
        apns_tokens = [dt.token for dt in device_tokens if dt.platform == DevicePlatform.ios]

        results = []

        # Send via FCM (Android + Web)
        if fcm_tokens:
            fcm_results = await self.fcm.send(fcm_tokens, message)
            results.extend(fcm_results)

        # Send via APNs (iOS)
        if apns_tokens:
            apns_results = await self.apns.send(apns_tokens, message)
            results.extend(apns_results)

        return results

    async def send_to_platform(
        self,
        platform: DevicePlatform,
        tokens: list[str],
        message: PushMessage,
    ) -> list[PushResult]:
        """Send push notification to specific platform tokens."""
        provider = self._get_provider(platform)
        return await provider.send(tokens, message)

    async def close(self):
        """Close all provider connections."""
        await self.fcm.close()
        await self.apns.close()


# Convenience function for dependency injection
async def get_push_service() -> PushNotificationService:
    """Get push notification service instance."""
    return PushNotificationService()