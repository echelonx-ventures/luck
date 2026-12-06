"""FastAPI routes for webhook management."""

from __future__ import annotations

from datetime import UTC

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db

from .models import WebhookDelivery, WebhookEndpoint
from .schemas import (
    WebhookDeliveryOut,
    WebhookEndpointCreate,
    WebhookEndpointOut,
    WebhookEndpointUpdate,
    WebhookEventTypeOut,
    WebhookTestRequest,
)
from .service import WebhookService, get_webhook_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


# Dependency to get webhook service
async def _get_service(db: AsyncSession = Depends(get_db)) -> WebhookService:
    return await get_webhook_service(db)


@router.get("/event-types", response_model=list[WebhookEventTypeOut])
async def list_event_types() -> list[WebhookEventTypeOut]:
    """List all available webhook event types."""
    event_types = [
        # Billing
        WebhookEventTypeOut(value="invoice.created", label="Invoice Created", category="billing", description="New invoice generated"),
        WebhookEventTypeOut(value="invoice.updated", label="Invoice Updated", category="billing", description="Invoice details changed"),
        WebhookEventTypeOut(value="invoice.paid", label="Invoice Paid", category="billing", description="Invoice marked as paid"),
        WebhookEventTypeOut(value="invoice.payment_failed", label="Invoice Payment Failed", category="billing", description="Payment attempt failed"),
        WebhookEventTypeOut(value="subscription.created", label="Subscription Created", category="billing", description="New subscription started"),
        WebhookEventTypeOut(value="subscription.updated", label="Subscription Updated", category="billing", description="Subscription plan changed"),
        WebhookEventTypeOut(value="subscription.canceled", label="Subscription Canceled", category="billing", description="Subscription canceled"),
        WebhookEventTypeOut(value="subscription.renewed", label="Subscription Renewed", category="billing", description="Subscription auto-renewed"),
        WebhookEventTypeOut(value="payment.succeeded", label="Payment Succeeded", category="billing", description="Payment completed successfully"),
        WebhookEventTypeOut(value="payment.failed", label="Payment Failed", category="billing", description="Payment failed"),
        WebhookEventTypeOut(value="payment.refunded", label="Payment Refunded", category="billing", description="Payment refunded"),
        WebhookEventTypeOut(value="dispute.created", label="Dispute Created", category="billing", description="Chargeback/dispute opened"),
        WebhookEventTypeOut(value="dispute.closed", label="Dispute Closed", category="billing", description="Dispute resolved"),

        # Charts
        WebhookEventTypeOut(value="chart.created", label="Chart Created", category="charts", description="New birth chart created"),
        WebhookEventTypeOut(value="chart.updated", label="Chart Updated", category="charts", description="Chart details changed"),
        WebhookEventTypeOut(value="chart.completed", label="Chart Completed", category="charts", description="Chart calculation completed"),

        # Users
        WebhookEventTypeOut(value="user.created", label="User Created", category="users", description="New user registered"),
        WebhookEventTypeOut(value="user.updated", label="User Updated", category="users", description="User profile updated"),
        WebhookEventTypeOut(value="user.deleted", label="User Deleted", category="users", description="User account deleted"),

        # Tenants
        WebhookEventTypeOut(value="tenant.created", label="Tenant Created", category="tenants", description="New tenant created"),
        WebhookEventTypeOut(value="tenant.updated", label="Tenant Updated", category="tenants", description="Tenant settings changed"),

        # Custom
        WebhookEventTypeOut(value="custom", label="Custom Event", category="custom", description="Custom application event"),
    ]
    return event_types


@router.post("/endpoints", response_model=WebhookEndpointOut, status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    data: WebhookEndpointCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: WebhookService = Depends(_get_service),
) -> WebhookEndpointOut:
    """Create a new webhook endpoint."""
    # Get user's tenant
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    endpoint = await service.create_endpoint(current_user.tenant_id, data)
    return WebhookEndpointOut.model_validate(endpoint)


@router.get("/endpoints", response_model=list[WebhookEndpointOut])
async def list_endpoints(
    active_only: bool = Query(False, description="Only active endpoints"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> list[WebhookEndpointOut]:
    """List webhook endpoints for current user's tenant."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    endpoints = await service.list_endpoints(
        current_user.tenant_id, active_only=active_only, limit=limit, offset=offset
    )
    return [WebhookEndpointOut.model_validate(ep) for ep in endpoints]


@router.get("/endpoints/{endpoint_id}", response_model=WebhookEndpointOut)
async def get_endpoint(
    endpoint_id: int,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> WebhookEndpointOut:
    """Get a specific webhook endpoint."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    endpoint = await service.get_endpoint(endpoint_id, current_user.tenant_id)
    if not endpoint:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")

    return WebhookEndpointOut.model_validate(endpoint)


@router.patch("/endpoints/{endpoint_id}", response_model=WebhookEndpointOut)
async def update_endpoint(
    endpoint_id: int,
    data: WebhookEndpointUpdate,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> WebhookEndpointOut:
    """Update a webhook endpoint."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    endpoint = await service.update_endpoint(endpoint_id, current_user.tenant_id, data)
    if not endpoint:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")

    return WebhookEndpointOut.model_validate(endpoint)


@router.delete("/endpoints/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_endpoint(
    endpoint_id: int,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
):
    """Delete a webhook endpoint."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    deleted = await service.delete_endpoint(endpoint_id, current_user.tenant_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")


@router.get("/endpoints/{endpoint_id}/deliveries", response_model=list[WebhookDeliveryOut])
async def list_deliveries(
    endpoint_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> list[WebhookDeliveryOut]:
    """Get delivery history for an endpoint."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    deliveries = await service.get_deliveries(
        endpoint_id, current_user.tenant_id, limit=limit, offset=offset
    )
    return [WebhookDeliveryOut.model_validate(d) for d in deliveries]


@router.post("/test", response_model=WebhookDeliveryOut)
async def test_webhook(
    request: WebhookTestRequest,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> WebhookDeliveryOut:
    """Send a test webhook to an endpoint."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    # Verify endpoint belongs to tenant
    endpoint = await service.get_endpoint(request.endpoint_id, current_user.tenant_id)
    if not endpoint:
        raise HTTPException(status_code=404, detail="Webhook endpoint not found")

    # Create a test delivery
    from datetime import datetime

    payload = {
        "event": request.event_type,
        "timestamp": datetime.now(UTC).isoformat(),
        "tenant_id": current_user.tenant_id,
        "data": request.test_data,
    }

    signature = service._generate_signature(endpoint.secret, payload)
    payload["signature"] = signature

    delivery = WebhookDelivery(
        endpoint_id=endpoint.id,
        event_type=request.event_type,
        payload=payload,
        request_headers=service._build_request_headers(endpoint, payload),
        request_body=payload,  # Will be JSON stringified
        attempt=1,
    )
    service.session.add(delivery)
    await service.session.flush()

    # Actually deliver it
    result = await service.deliver_webhook(delivery.id)

    return WebhookDeliveryOut.model_validate(delivery)


@router.post("/deliveries/{delivery_id}/retry", response_model=WebhookDeliveryOut)
async def retry_delivery(
    delivery_id: int,
    current_user: User = Depends(get_current_user),
    service: WebhookService = Depends(_get_service),
) -> WebhookDeliveryOut:
    """Retry a failed webhook delivery."""
    if not current_user.tenant_id:
        raise HTTPException(status_code=400, detail="User has no tenant")

    # Get delivery and verify it belongs to tenant's endpoint
    from sqlalchemy import select
    result = await service.session.execute(
        select(WebhookDelivery)
        .join(WebhookEndpoint)
        .where(
            WebhookDelivery.id == delivery_id,
            WebhookEndpoint.tenant_id == current_user.tenant_id,
        )
    )
    delivery = result.scalar_one_or_none()
    if not delivery:
        raise HTTPException(status_code=404, detail="Delivery not found")

    result = await service.retry_delivery(delivery_id)
    return WebhookDeliveryOut.model_validate(delivery)