"""Notifications module — in-app notifications and push notifications for users."""

from .push_models import DevicePlatform, DeviceToken
from .push_schemas import (
    DeviceTokenCreate,
    DeviceTokenUpdate,
    DeviceTokenOut,
    PushMessageCreate,
    PushSendRequest,
    PushSendResult,
    PushTestRequest,
)
from .push_service import PushNotificationService, PushMessage, PushResult, get_push_service

__all__ = [
    "DevicePlatform",
    "DeviceToken",
    "DeviceTokenCreate",
    "DeviceTokenUpdate",
    "DeviceTokenOut",
    "PushMessageCreate",
    "PushSendRequest",
    "PushSendResult",
    "PushTestRequest",
    "PushNotificationService",
    "PushMessage",
    "PushResult",
    "get_push_service",
]