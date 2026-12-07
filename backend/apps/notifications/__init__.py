"""Notifications module — in-app notifications and push notifications for users."""

from .push_models import DevicePlatform, DeviceToken
from .push_schemas import (
    DeviceTokenCreate,
    DeviceTokenOut,
    DeviceTokenUpdate,
    PushMessageCreate,
    PushSendRequest,
    PushSendResult,
    PushTestRequest,
)
from .push_service import (
    PushMessage,
    PushNotificationService,
    PushResult,
    get_push_service,
)

__all__ = [
    "DevicePlatform",
    "DeviceToken",
    "DeviceTokenCreate",
    "DeviceTokenOut",
    "DeviceTokenUpdate",
    "PushMessage",
    "PushMessageCreate",
    "PushNotificationService",
    "PushResult",
    "PushSendRequest",
    "PushSendResult",
    "PushTestRequest",
    "get_push_service",
]
