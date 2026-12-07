"""Pydantic schemas for AI chat."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# ---------------------------------------------------------------------------
# Chat Session Schemas
# ---------------------------------------------------------------------------

class ChatSessionCreate(BaseModel):
    """Request to create a new chat session."""
    title: Annotated[str | None, StringConstraints(max_length=255)] = None
    system_prompt: str | None = None
    context_chart_id: uuid.UUID | None = None
    language: Annotated[str, StringConstraints(pattern=r"^[a-z]{2}$")] = "en"


class ChatSessionUpdate(BaseModel):
    """Request to update a chat session."""
    title: Annotated[str | None, StringConstraints(max_length=255)] = None
    status: Literal["active", "closed", "archived"] | None = None
    system_prompt: str | None = None
    context_chart_id: uuid.UUID | None = None
    language: Annotated[str | None, StringConstraints(pattern=r"^[a-z]{2}$")] = None


class ChatSessionRead(BaseModel):
    """Chat session response."""
    id: uuid.UUID
    user_id: int
    tenant_id: int
    title: str
    status: Literal["active", "closed", "archived"]
    system_prompt: str | None
    context_chart_id: uuid.UUID | None
    language: str
    message_count: int
    total_tokens_used: int
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class ChatSessionList(BaseModel):
    """Paginated list of chat sessions."""
    items: list[ChatSessionRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Chat Message Schemas
# ---------------------------------------------------------------------------

class ChatMessageCreate(BaseModel):
    """Request to send a message in a chat session."""
    content: Annotated[str, StringConstraints(min_length=1, max_length=32000)]
    role: Literal["user", "assistant", "system"] = "user"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessageRead(BaseModel):
    """Chat message response."""
    id: uuid.UUID
    session_id: uuid.UUID
    role: Literal["user", "assistant", "system"]
    content: str
    tokens_used: int
    model_used: str | None
    metadata: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatMessageList(BaseModel):
    """Paginated list of chat messages."""
    items: list[ChatMessageRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Chat Completion Schemas
# ---------------------------------------------------------------------------

class ChatCompletionRequest(BaseModel):
    """Request for AI chat completion."""
    session_id: uuid.UUID
    message: Annotated[str, StringConstraints(min_length=1, max_length=32000)]
    temperature: Annotated[float, Field(ge=0.0, le=2.0)] = 0.7
    max_tokens: Annotated[int | None, Field(ge=1, le=8192)] = None
    stream: bool = False


class ChatCompletionResponse(BaseModel):
    """AI chat completion response."""
    message: ChatMessageRead
    session: ChatSessionRead


class StreamingChatChunk(BaseModel):
    """Single chunk in a streaming chat response."""
    delta: str
    done: bool
    message_id: uuid.UUID | None = None
    tokens_used: int | None = None


# ---------------------------------------------------------------------------
# Astrologer Booking Schemas
# ---------------------------------------------------------------------------

class AstrologerBookingCreate(BaseModel):
    """Request to book an astrologer consultation."""
    astrologer_id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    astrologer_name: Annotated[str, StringConstraints(min_length=1, max_length=255)]
    astrologer_specialization: Annotated[str | None, StringConstraints(max_length=255)] = None
    scheduled_at: datetime
    duration_minutes: Annotated[int, Field(ge=15, le=180)] = 30
    timezone: Annotated[str, StringConstraints(max_length=50)] = "UTC"
    price_cents: Annotated[int, Field(ge=0)] = 0
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")] = "USD"
    user_notes: str | None = None
    chart_id: uuid.UUID | None = None


class AstrologerBookingUpdate(BaseModel):
    """Request to update a booking (admin/astrologer)."""
    status: Literal["pending", "confirmed", "cancelled", "completed"] | None = None
    astrologer_notes: str | None = None
    confirmed_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    payment_intent_id: Annotated[str | None, StringConstraints(max_length=100)] = None
    paid: bool | None = None


class AstrologerBookingRead(BaseModel):
    """Astrologer booking response."""
    id: uuid.UUID
    user_id: int
    tenant_id: int
    astrologer_id: str
    astrologer_name: str
    astrologer_specialization: str | None
    scheduled_at: datetime
    duration_minutes: int
    timezone: str
    status: str
    price_cents: int
    currency: str
    payment_intent_id: str | None
    paid: bool
    user_notes: str | None
    astrologer_notes: str | None
    chart_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class AstrologerBookingList(BaseModel):
    """Paginated list of astrologer bookings."""
    items: list[AstrologerBookingRead]
    total: int
    page: int
    page_size: int
    total_pages: int


# ---------------------------------------------------------------------------
# Usage / Limits Schemas
# ---------------------------------------------------------------------------

class ChatUsageRead(BaseModel):
    """Current chat usage for a user."""
    messages_this_month: int
    messages_limit: int
    tokens_this_month: int
    tokens_limit: int
    sessions_this_month: int
    sessions_limit: int
    tier: str
    can_chat: bool
    limit_exceeded: bool


# ---------------------------------------------------------------------------
# AI Model Configuration Schemas
# ---------------------------------------------------------------------------

class AIModelConfig(BaseModel):
    """Configuration for an AI model."""
    model_id: str
    name: str
    provider: Literal["ollama", "llamacpp", "onnx", "openai", "anthropic"]
    max_tokens: int
    context_window: int
    supports_streaming: bool
    supports_tools: bool
    default_temperature: float
    description: str | None = None


class AIModelList(BaseModel):
    """List of available AI models."""
    models: list[AIModelConfig]
    default_model: str
