"""FastAPI router for AI chat endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from apps.ai_chat.schemas import (
    AIModelList,
    AstrologerBookingCreate,
    AstrologerBookingList,
    AstrologerBookingRead,
    AstrologerBookingUpdate,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessageCreate,
    ChatMessageList,
    ChatMessageRead,
    ChatSessionCreate,
    ChatSessionList,
    ChatSessionRead,
    ChatSessionUpdate,
    ChatUsageRead,
)
from apps.ai_chat.service import (
    add_message,
    cancel_booking,
    chat_completion,
    chat_completion_stream,
    create_booking,
    create_chat_session,
    delete_chat_session,
    delete_message,
    get_available_models,
    get_available_slots,
    get_booking,
    get_chat_session,
    get_chat_usage,
    get_messages,
    list_bookings,
    list_chat_sessions,
    update_booking,
    update_chat_session,
)
from apps.auth.dependencies import get_current_user
from apps.auth.models import User
from core.database import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/ai-chat", tags=["AI Chat"])


# ---------------------------------------------------------------------------
# Chat Sessions
# ---------------------------------------------------------------------------

@router.post("/sessions", response_model=ChatSessionRead, status_code=status.HTTP_201_CREATED)
async def create_session(
    data: ChatSessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new AI chat session."""
    return await create_chat_session(db, current_user.id, current_user.tenant_id, data)


@router.get("/sessions", response_model=ChatSessionList)
async def list_sessions(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: str | None = Query(None, pattern="^(active|closed|archived)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List chat sessions for the current user."""
    return await list_chat_sessions(db, current_user.id, page, page_size, status)


@router.get("/sessions/{session_id}", response_model=ChatSessionRead)
async def get_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a chat session by ID."""
    return await get_chat_session(db, session_id, current_user.id)


@router.patch("/sessions/{session_id}", response_model=ChatSessionRead)
async def update_session(
    session_id: uuid.UUID,
    data: ChatSessionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a chat session."""
    return await update_chat_session(db, session_id, current_user.id, data)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete (archive) a chat session."""
    await delete_chat_session(db, session_id, current_user.id)


# ---------------------------------------------------------------------------
# Chat Messages
# ---------------------------------------------------------------------------

@router.post(
    "/sessions/{session_id}/messages",
    response_model=ChatMessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_session_message(
    session_id: uuid.UUID,
    data: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a message to a chat session (typically used for system messages or manual insertion)."""
    return await add_message(db, session_id, current_user.id, data)


@router.get("/sessions/{session_id}/messages", response_model=ChatMessageList)
async def list_session_messages(
    session_id: uuid.UUID,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List messages in a chat session."""
    return await get_messages(db, session_id, current_user.id, page, page_size)


@router.delete(
    "/sessions/{session_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_session_message(
    session_id: uuid.UUID,
    message_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a message from a chat session."""
    await delete_message(db, session_id, message_id, current_user.id)


# ---------------------------------------------------------------------------
# Chat Completion (AI Response)
# ---------------------------------------------------------------------------

@router.post("/completions", response_model=ChatCompletionResponse)
async def create_completion(
    request: ChatCompletionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate an AI chat completion (non-streaming)."""
    return await chat_completion(db, current_user.id, request)


@router.post("/completions/stream")
async def create_completion_stream(
    request: ChatCompletionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a streaming AI chat completion."""
    async def event_generator():
        async for chunk in chat_completion_stream(db, current_user.id, request):
            yield f"data: {chunk.model_dump_json()}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Usage / Limits
# ---------------------------------------------------------------------------

@router.get("/usage", response_model=ChatUsageRead)
async def get_usage(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get current chat usage and limits for the user."""
    return await get_chat_usage(db, current_user.id)


# ---------------------------------------------------------------------------
# AI Models
# ---------------------------------------------------------------------------

@router.get("/models", response_model=AIModelList)
async def list_models():
    """List available AI models."""
    return get_available_models()


# ---------------------------------------------------------------------------
# Astrologer Bookings
# ---------------------------------------------------------------------------

@router.post("/bookings", response_model=AstrologerBookingRead, status_code=status.HTTP_201_CREATED)
async def create_astrologer_booking(
    data: AstrologerBookingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Book a consultation with a human astrologer."""
    return await create_booking(db, current_user.id, current_user.tenant_id, data)


@router.get("/bookings", response_model=AstrologerBookingList)
async def list_astrologer_bookings(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: str | None = Query(None, pattern="^(pending|confirmed|cancelled|completed)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List astrologer bookings for the current user."""
    return await list_bookings(db, current_user.id, page, page_size, status)


@router.get("/bookings/{booking_id}", response_model=AstrologerBookingRead)
async def get_astrologer_booking(
    booking_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get an astrologer booking by ID."""
    return await get_booking(db, booking_id, current_user.id)


@router.patch("/bookings/{booking_id}", response_model=AstrologerBookingRead)
async def update_astrologer_booking(
    booking_id: uuid.UUID,
    data: AstrologerBookingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an astrologer booking (user can add notes, cancel)."""
    return await update_booking(db, booking_id, current_user.id, data)


@router.delete("/bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_astrologer_booking(
    booking_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Cancel an astrologer booking."""
    await cancel_booking(db, booking_id, current_user.id)


@router.get("/astrologers/{astrologer_id}/slots", response_model=list[str])
async def get_astrologer_slots(
    astrologer_id: str,
    date: str,  # ISO date string
    duration_minutes: Annotated[int, Query(ge=15, le=180)] = 30,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available time slots for an astrologer on a specific date."""
    from datetime import datetime
    try:
        target_date = datetime.fromisoformat(date.replace("Z", "+00:00"))
    except ValueError as err:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use ISO format (YYYY-MM-DD).",
        ) from err

    slots = await get_available_slots(db, astrologer_id, target_date, duration_minutes)
    return [slot.isoformat() for slot in slots]
