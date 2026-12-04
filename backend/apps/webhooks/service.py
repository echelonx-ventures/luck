"""Webhook delivery service with retry and signature verification."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .models import WebhookDelivery, WebhookEndpoint, WebhookEventType
from .schemas import WebhookEndpointCreate, WebhookEndpointUpdate, WebhookPayload

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    """Result of a webhook delivery attempt."""
    success: bool
    response_status: int | None = None
    response_body: str | None = None
    response_headers: dict | None = None
    error_message: str | None = None
    duration_ms: int | None = None


class WebhookService:
    """Service for managing webhook endpoints and delivering events."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # =========================================================================
    # Endpoint CRUD
    # =========================================================================

    async def create_endpoint(self, tenant_id: int, data: WebhookEndpointCreate) -> WebhookEndpoint:
        """Create a new webhook endpoint."""
        endpoint = WebhookEndpoint(
            tenant_id=tenant_id,
            name=data.name,
            url=data.url,
            secret=data.secret,
            events=data.events,
            is_active=data.is_active,
            description=data.description,
            max_retries=data.max_retries,
            retry_delay_base=data.retry_delay_base,
            timeout=data.timeout,
            custom_headers=data.custom_headers,
        )
        self.session.add(endpoint)
        await self.session.flush()
        return endpoint

    async def list_endpoints(
        self, tenant_id: int, *, active_only: bool = False, limit: int = 50, offset: int = 0
    ) -> list[WebhookEndpoint]:
        """List webhook endpoints for a tenant."""
        query = select(WebhookEndpoint).where(WebhookEndpoint.tenant_id == tenant_id)
        if active_only:
            query = query.where(WebhookEndpoint.is_active == True)  # noqa: E712
        query = query.order_by(WebhookEndpoint.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_endpoint(self, endpoint_id: int, tenant_id: int) -> WebhookEndpoint | None:
        """Get a specific webhook endpoint."""
        result = await self.session.execute(
            select(WebhookEndpoint).where(
                WebhookEndpoint.id == endpoint_id,
                WebhookEndpoint.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def update_endpoint(
        self, endpoint_id: int, tenant_id: int, data: WebhookEndpointUpdate
    ) -> WebhookEndpoint | None:
        """Update a webhook endpoint."""
        endpoint = await self.get_endpoint(endpoint_id, tenant_id)
        if not endpoint:
            return None

        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(endpoint, key, value)

        endpoint.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return endpoint

    async def delete_endpoint(self, endpoint_id: int, tenant_id: int) -> bool:
        """Delete a webhook endpoint."""
        endpoint = await self.get_endpoint(endpoint_id, tenant_id)
        if not endpoint:
            return False

        await self.session.delete(endpoint)
        await self.session.flush()
        return True

    # =========================================================================
    # Event Delivery
    # =========================================================================

    async def trigger_event(
        self,
        tenant_id: int,
        event_type: str,
        data: dict[str, Any],
        exclude_endpoint_ids: list[int] | None = None,
    ) -> list[WebhookDelivery]:
        """Trigger a webhook event to all matching endpoints for a tenant."""
        # Find endpoints subscribed to this event
        query = select(WebhookEndpoint).where(
            WebhookEndpoint.tenant_id == tenant_id,
            WebhookEndpoint.is_active == True,  # noqa: E712
        )
        result = await self.session.execute(query)
        endpoints = list(result.scalars().all())

        # Filter by event subscription
        matching_endpoints = [
            ep for ep in endpoints
            if event_type in ep.events or "*" in ep.events
        ]

        if exclude_endpoint_ids:
            matching_endpoints = [ep for ep in matching_endpoints if ep.id not in exclude_endpoint_ids]

        if not matching_endpoints:
            logger.debug(f"No endpoints subscribed to {event_type} for tenant {tenant_id}")
            return []

        # Create delivery records
        deliveries = []
        for endpoint in matching_endpoints:
            payload = WebhookPayload(
                event=event_type,
                timestamp=datetime.now(timezone.utc),
                tenant_id=tenant_id,
                data=data,
            )

            # Generate signature
            payload_dict = payload.model_dump(exclude={"signature"})
            signature = self._generate_signature(endpoint.secret, payload_dict)
            payload.signature = signature

            delivery = WebhookDelivery(
                endpoint_id=endpoint.id,
                event_type=event_type,
                payload=payload_dict,
                request_headers=self._build_request_headers(endpoint, payload_dict),
                request_body=json.dumps(payload_dict),
                attempt=1,
            )
            self.session.add(delivery)
            deliveries.append(delivery)

        await self.session.flush()

        # Deliver asynchronously (fire and forget - actual delivery happens in background)
        # In production, this would be queued to a task queue
        for delivery in deliveries:
            # We don't await here to avoid blocking; delivery is handled by background worker
            pass

        return deliveries

    async def deliver_webhook(self, delivery_id: int) -> DeliveryResult:
        """Deliver a single webhook (called by background worker)."""
        result = await self.session.execute(
            select(WebhookDelivery).where(WebhookDelivery.id == delivery_id)
        )
        delivery = result.scalar_one_or_none()
        if not delivery:
            logger.warning(f"Delivery {delivery_id} not found")
            return DeliveryResult(success=False, error_message="Delivery not found")

        endpoint = await self.session.get(WebhookEndpoint, delivery.endpoint_id)
        if not endpoint or not endpoint.is_active:
            return DeliveryResult(success=False, error_message="Endpoint not found or inactive")

        # Build request
        headers = self._build_request_headers(endpoint, delivery.payload)
        body = delivery.request_body

        start_time = time.time()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(endpoint.timeout)) as client:
                response = await client.post(
                    endpoint.url,
                    content=body,
                    headers=headers,
                )
            duration_ms = int((time.time() - start_time) * 1000)

            result = DeliveryResult(
                success=response.is_success,
                response_status=response.status_code,
                response_body=response.text,
                response_headers=dict(response.headers),
                duration_ms=duration_ms,
                error_message=None if response.is_success else f"HTTP {response.status_code}",
            )
        except httpx.TimeoutException:
            duration_ms = int((time.time() - start_time) * 1000)
            result = DeliveryResult(
                success=False,
                error_message="Request timeout",
                duration_ms=duration_ms,
            )
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            result = DeliveryResult(
                success=False,
                error_message=str(e),
                duration_ms=duration_ms,
            )

        # Update delivery record
        delivery.response_status = result.response_status
        delivery.response_headers = result.response_headers or {}
        delivery.response_body = result.response_body
        delivery.success = result.success
        delivery.error_message = result.error_message
        delivery.duration_ms = result.duration_ms
        delivery.completed_at = datetime.now(timezone.utc)

        if result.success:
            delivery.next_retry_at = None
        elif delivery.attempt < endpoint.max_retries:
            # Schedule retry with exponential backoff
            delay = endpoint.retry_delay_base * (2 ** (delivery.attempt - 1))
            from datetime import timedelta
            delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
            delivery.attempt += 1
        else:
            delivery.next_retry_at = None  # Max retries exceeded

        # Update endpoint stats
        endpoint.total_deliveries += 1
        if result.success:
            endpoint.successful_deliveries += 1
            endpoint.last_triggered_at = datetime.now(timezone.utc)
        else:
            endpoint.failed_deliveries += 1

        await self.session.flush()
        return result

    async def retry_delivery(self, delivery_id: int) -> DeliveryResult:
        """Manually retry a failed delivery."""
        result = await self.session.execute(
            select(WebhookDelivery).where(WebhookDelivery.id == delivery_id)
        )
        delivery = result.scalar_one_or_none()
        if not delivery:
            return DeliveryResult(success=False, error_message="Delivery not found")

        # Reset for retry
        delivery.attempt = 1
        delivery.next_retry_at = None
        delivery.success = False
        delivery.error_message = None
        delivery.response_status = None
        delivery.response_body = None
        delivery.response_headers = {}
        delivery.duration_ms = None
        delivery.completed_at = None

        await self.session.flush()
        return await self.deliver_webhook(delivery_id)

    async def get_deliveries(
        self,
        endpoint_id: int,
        tenant_id: int,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WebhookDelivery]:
        """Get delivery history for an endpoint."""
        # Verify endpoint belongs to tenant
        endpoint = await self.get_endpoint(endpoint_id, tenant_id)
        if not endpoint:
            return []

        query = (
            select(WebhookDelivery)
            .where(WebhookDelivery.endpoint_id == endpoint_id)
            .order_by(WebhookDelivery.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_pending_retries(self, limit: int = 100) -> list[WebhookDelivery]:
        """Get deliveries that are pending retry (for background worker)."""
        now = datetime.now(timezone.utc)
        query = (
            select(WebhookDelivery)
            .where(
                WebhookDelivery.success == False,  # noqa: E712
                WebhookDelivery.next_retry_at.is_not(None),
                WebhookDelivery.next_retry_at <= now,
            )
            .order_by(WebhookDelivery.next_retry_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    # =========================================================================
    # Signature Verification
    # =========================================================================

    def _generate_signature(self, secret: str, payload: dict[str, Any]) -> str:
        """Generate HMAC-SHA256 signature for webhook payload."""
        # Create canonical payload string
        canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        signature = hmac.new(
            secret.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={signature}"

    def _build_request_headers(self, endpoint: WebhookEndpoint, payload: dict[str, Any]) -> dict[str, str]:
        """Build HTTP headers for webhook request."""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Luck-Webhooks/1.0",
            "X-Luck-Event": str(payload.get("event", "")),
            "X-Luck-Timestamp": str(payload.get("timestamp", "")),
            "X-Luck-Signature": payload.get("signature", ""),
            "X-Luck-Delivery": "",  # Will be filled in by delivery
        }
        # Add custom headers
        headers.update(endpoint.custom_headers or {})
        return headers

    @staticmethod
    def verify_signature(secret: str, payload: dict[str, Any], signature: str) -> bool:
        """Verify webhook signature."""
        expected = WebhookService(None)._generate_signature(secret, payload)
        return hmac.compare_digest(expected, signature)


async def get_webhook_service(session: AsyncSession) -> WebhookService:
    """Dependency injection for WebhookService."""
    return WebhookService(session)