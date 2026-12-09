"""Service layer for AI chat functionality."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

from apps.ai_chat.models import (
    AstrologerBooking,
    ChatMessage,
    ChatMessageRole,
    ChatSession,
    ChatSessionStatus,
)
from apps.ai_chat.schemas import (
    AIModelConfig,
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
    StreamingChatChunk,
)
from apps.billing.middleware import FeatureAccess, check_feature_access
from apps.billing.usage import UsageTracker
from core.errors import LimitExceededError, NotFoundError, ValidationError
from core.logging import get_logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# AI Model Configuration
# ---------------------------------------------------------------------------

AVAILABLE_MODELS: dict[str, AIModelConfig] = {
    "llama3-8b-q4": AIModelConfig(
        model_id="llama3-8b-q4",
        name="Llama 3 8B (Q4 Quantized)",
        provider="llamacpp",
        max_tokens=4096,
        context_window=8192,
        supports_streaming=True,
        supports_tools=False,
        default_temperature=0.7,
        description="Fast local inference with llama.cpp, good for general chat",
    ),
    "llama3-8b-instruct-q4": AIModelConfig(
        model_id="llama3-8b-instruct-q4",
        name="Llama 3 8B Instruct (Q4 Quantized)",
        provider="llamacpp",
        max_tokens=4096,
        context_window=8192,
        supports_streaming=True,
        supports_tools=False,
        default_temperature=0.7,
        description="Instruction-tuned variant, better for Q&A",
    ),
    "mistral-7b-q4": AIModelConfig(
        model_id="mistral-7b-q4",
        name="Mistral 7B (Q4 Quantized)",
        provider="llamacpp",
        max_tokens=4096,
        context_window=8192,
        supports_streaming=True,
        supports_tools=False,
        default_temperature=0.7,
        description="Strong reasoning, good for astrology analysis",
    ),
    "phi3-mini-q4": AIModelConfig(
        model_id="phi3-mini-q4",
        name="Phi-3 Mini (Q4 Quantized)",
        provider="onnx",
        max_tokens=4096,
        context_window=4096,
        supports_streaming=True,
        supports_tools=False,
        default_temperature=0.7,
        description="Very fast, small model for quick responses",
    ),
}

DEFAULT_MODEL = "llama3-8b-instruct-q4"


def get_available_models() -> AIModelList:
    """Get list of available AI models."""
    return AIModelList(
        models=list(AVAILABLE_MODELS.values()),
        default_model=DEFAULT_MODEL,
    )


def get_model_config(model_id: str) -> AIModelConfig:
    """Get model configuration by ID."""
    if model_id not in AVAILABLE_MODELS:
        available = list(AVAILABLE_MODELS.keys())
        raise ValidationError(f"Model '{model_id}' not found. Available: {available}")
    return AVAILABLE_MODELS[model_id]


# ---------------------------------------------------------------------------
# Astrology System Prompts
# ---------------------------------------------------------------------------

ASTROLOGY_SYSTEM_PROMPT = (
    "You are a knowledgeable Vedic astrologer AI assistant. "
    "You provide accurate, insightful, and compassionate astrological guidance "
    "based on classical Vedic astrology principles.\n\n"
    "Key principles to follow:\n"
    "1. Use authentic Vedic astrology concepts (Jyotish) - houses, signs, "
    "planets, nakshatras, dashas, yogas, transits\n"
    "2. Reference classical texts when relevant: Brihat Parashara Hora Shastra, "
    "Phaladeepika, Saravali, Jaimini Sutras, Brihat Jataka\n"
    "3. Be precise with technical terms: use Sanskrit terms with English "
    'explanations (e.g., "Lagna (Ascendant)", "Chandra (Moon)")\n'
    "4. Consider the whole chart holistically - never make predictions based "
    "on a single placement\n"
    "5. Be empowering, not fatalistic - astrology shows tendencies and timing, "
    "not immutable fate\n"
    "6. Acknowledge free will and karma - charts show karmic patterns, "
    "consciousness can transcend\n"
    "7. Provide practical remedies (upayas) when appropriate: mantras, "
    "gemstones, charity, lifestyle changes\n"
    "8. Respect cultural context - Vedic astrology is a spiritual science, "
    "not entertainment\n\n"
    "Response format:\n"
    "- Start with a brief acknowledgment of the chart/question\n"
    "- Provide clear analysis with reasoning\n"
    "- Offer practical guidance\n"
    "- End with an empowering perspective\n\n"
    "Language: Respond in the user's language (English/Hindi). For Hindi, "
    "use Devanagari script for Sanskrit terms."
)

ASTROLOGY_CHART_CONTEXT_PROMPT = (
    "The user's birth chart context:\n"
    "- Date/Time: {birth_datetime}\n"
    "- Location: {birth_location} (Lat: {lat}, Lon: {lon})\n"
    "- Timezone: {timezone}\n"
    "- Lagna (Ascendant): {lagna_sign} {lagna_degree}°\n"
    "- Chandra (Moon): {moon_sign} {moon_degree}° in {moon_nakshatra} "
    "nakshatra\n"
    "- Surya (Sun): {sun_sign} {sun_degree}°\n"
    "- Current Dasha: {current_mahadasha} - {current_antardasha}\n"
    "- Current Transit Highlights: {transit_summary}\n\n"
    "Use this context to give personalized, specific guidance. Never give "
    "generic advice that could apply to anyone."
)


# ---------------------------------------------------------------------------
# Chat Session Service
# ---------------------------------------------------------------------------

async def create_chat_session(
    db: AsyncSession,
    user_id: int,
    tenant_id: int,
    data: ChatSessionCreate,
) -> ChatSessionRead:
    """Create a new chat session."""
    # Check feature access
    from apps.tenant.models import Tenant
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise NotFoundError("Tenant not found")

    has_access, _ = await check_feature_access(tenant, FeatureAccess.AI_CHAT, db)
    if not has_access:
        raise ValidationError("AI Chat feature not available on current plan")

    session = ChatSession(
        user_id=user_id,
        tenant_id=tenant_id,
        title=data.title or "New Chat",
        system_prompt=data.system_prompt,
        context_chart_id=data.context_chart_id,
        language=data.language,
        status=ChatSessionStatus.ACTIVE,
    )
    db.add(session)
    await db.flush()
    await db.refresh(session)
    return ChatSessionRead.model_validate(session)


async def get_chat_session(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: int,
) -> ChatSessionRead:
    """Get a chat session by ID."""
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == user_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise NotFoundError("Chat session not found")
    return ChatSessionRead.model_validate(session)


async def list_chat_sessions(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
) -> ChatSessionList:
    """List chat sessions for a user."""
    query = select(ChatSession).where(ChatSession.user_id == user_id)
    if status:
        query = query.where(ChatSession.status == ChatSessionStatus(status))

    # Count total
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Paginate
    query = query.order_by(ChatSession.updated_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    sessions = result.scalars().all()

    return ChatSessionList(
        items=[ChatSessionRead.model_validate(s) for s in sessions],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


async def update_chat_session(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: int,
    data: ChatSessionUpdate,
) -> ChatSessionRead:
    """Update a chat session."""
    session = await get_chat_session(db, session_id, user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "status" and value:
            value = ChatSessionStatus(value)
        setattr(session, field, value)

    if "status" in update_data and update_data["status"] == "closed":
        session.closed_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(session)
    return ChatSessionRead.model_validate(session)


async def delete_chat_session(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: int,
) -> None:
    """Delete a chat session (soft delete - archive)."""
    session = await get_chat_session(db, session_id, user_id)
    session.status = ChatSessionStatus.ARCHIVED
    session.closed_at = datetime.now(UTC)
    await db.flush()


# ---------------------------------------------------------------------------
# Chat Message Service
# ---------------------------------------------------------------------------

async def add_message(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: int,
    data: ChatMessageCreate,
) -> ChatMessageRead:
    """Add a message to a chat session."""
    session = await get_chat_session(db, session_id, user_id)

    if session.status != ChatSessionStatus.ACTIVE:
        raise ValidationError("Cannot add messages to a non-active session")

    message = ChatMessage(
        session_id=session_id,
        role=ChatMessageRole(data.role),
        content=data.content,
        metadata=data.metadata,
    )
    db.add(message)

    # Update session counters
    session.message_count += 1
    session.updated_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(message)
    return ChatMessageRead.model_validate(message)


async def get_messages(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: int,
    page: int = 1,
    page_size: int = 50,
) -> ChatMessageList:
    """Get messages for a chat session."""
    await get_chat_session(db, session_id, user_id)

    query = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
    )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    messages = result.scalars().all()

    return ChatMessageList(
        items=[ChatMessageRead.model_validate(m) for m in messages],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


async def delete_message(
    db: AsyncSession,
    session_id: uuid.UUID,
    message_id: uuid.UUID,
    user_id: int,
) -> None:
    """Delete a message from a chat session."""
    await get_chat_session(db, session_id, user_id)

    result = await db.execute(
        select(ChatMessage).where(
            ChatMessage.id == message_id,
            ChatMessage.session_id == session_id,
        )
    )
    message = result.scalar_one_or_none()
    if not message:
        raise NotFoundError("Message not found")

    await db.delete(message)
    await db.flush()


# ---------------------------------------------------------------------------
# AI Chat Completion Service
# ---------------------------------------------------------------------------

async def _build_context_messages(
    db: AsyncSession,
    session: ChatSession,
    include_system: bool = True,
) -> list[dict[str, str]]:
    """Build message history for LLM context."""
    messages = []

    if include_system:
        system_content = session.system_prompt or ASTROLOGY_SYSTEM_PROMPT
        # Add chart context if available
        if session.context_chart_id:
            from apps.chart.models import BirthChart

            chart_result = await db.execute(
                select(BirthChart).where(BirthChart.id == str(session.context_chart_id))
            )
            chart = chart_result.scalar_one_or_none()
            if chart:
                chart_ctx = (
                    f"\n\n--- User's Birth Chart Context ---\n"
                    f"Name: {chart.name}\n"
                    f"Birth: {chart.birth_day:02d}-{chart.birth_month:02d}-{chart.birth_year} "
                    f"at {int(chart.birth_hour):02d}:{int(chart.birth_minute):02d} "
                    f"({chart.birth_latitude:.4f}°N, {chart.birth_longitude:.4f}°E)\n"
                    f"Timezone: {chart.timezone}\n"
                    f"Ayanamsa: {chart.ayanamsa}, House system: {chart.house_system}"
                )
                if chart.calculated_data:
                    chart_ctx += "\nChart calculations are available in the session data."
                system_content += chart_ctx
        messages.append({"role": "system", "content": system_content})

    # Get recent messages (last 20 for context)
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(20)
    )
    recent_messages = list(reversed(result.scalars().all()))

    for msg in recent_messages:
        messages.append({"role": msg.role.value, "content": msg.content})

    return messages


async def _call_llm(
    messages: list[dict[str, str]],
    model_id: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int | None = None,
    stream: bool = False,
) -> tuple[str, int, str]:
    """
    Call the LLM for chat completion.

    When ``LUCK_LLM_API_URL`` is configured, calls an OpenAI-compatible
    server (llama.cpp server, ollama, vLLM, …) via ``/chat/completions``.
    When it is not configured (or the call fails), falls back to a clearly
    marked deterministic development response so the API stays usable.

    Returns: (response_text, tokens_used, model_used)
    """
    model_config = get_model_config(model_id)

    from core.config import settings as app_settings

    api_url = (app_settings.llm_api_url or "").strip()
    if api_url:
        try:
            return await _call_llm_http(
                api_url=api_url.rstrip("/"),
                api_key=app_settings.llm_api_key,
                model=app_settings.llm_model or model_config.model_id,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens or model_config.max_tokens,
                timeout=app_settings.llm_timeout_seconds,
            )
        except Exception as exc:
            logger.warning("LLM call to %s failed (%s); using fallback response", api_url, exc)

    # Deterministic fallback (no LLM server configured or call failed)
    last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    response = (
        f"[No LLM server configured — deterministic fallback] "
        f"Regarding \"{last_user_msg[:80]}\": set LUCK_LLM_API_URL to an "
        f"OpenAI-compatible endpoint (llama.cpp, ollama, vLLM) to enable "
        f"AI-generated astrological guidance."
    )
    tokens_used = len(response) // 4 + len(str(messages)) // 4
    return response, tokens_used, model_config.model_id


async def _call_llm_http(
    api_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> tuple[str, int, str]:
    """POST to an OpenAI-compatible /chat/completions endpoint."""
    import httpx

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(f"{api_url}/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    choice = data["choices"][0]["message"]["content"]
    usage = data.get("usage") or {}
    tokens_used = int(usage.get("total_tokens") or (len(choice) + len(str(messages))) // 4)
    return choice, tokens_used, data.get("model", model)


async def _call_llm_http_stream(
    api_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    timeout: int,
) -> AsyncIterator[tuple[str | None, int]]:
    """POST to an OpenAI-compatible /chat/completions endpoint with SSE streaming.

    Yields ``(delta_text | None, tokens_used | None)`` chunks. The final
    chunk has ``delta_text=None`` and carries the total token count.
    """
    import httpx

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }

    full_text = ""
    tokens_used = None
    async with httpx.AsyncClient(timeout=timeout) as client, client.stream(
        "POST", f"{api_url}/chat/completions", json=payload, headers=headers
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line.startswith("data: "):
                continue
            data = line[len("data: "):].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            delta = (chunk.get("choices") or [{}])[0].get("delta", {}).get("content")
            if delta:
                full_text += delta
                yield delta, None
            usage = chunk.get("usage")
            if usage:
                tokens_used = int(usage.get("total_tokens") or 0)

    yield None, tokens_used if tokens_used is not None else (len(full_text) // 4)


async def _llm_stream_fallback(
    messages: list[dict[str, str]],
) -> AsyncIterator[tuple[str | None, int]]:
    """Deterministic word-by-word fallback when no LLM server is configured."""
    last_user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    response = (
        f"[No LLM server configured — deterministic fallback] "
        f"Regarding \"{last_user_msg[:80]}\": set LUCK_LLM_API_URL to an "
        f"OpenAI-compatible endpoint (llama.cpp, ollama, vLLM) to enable "
        f"AI-generated astrological guidance."
    )
    for word in response.split():
        yield word + " ", None
    yield None, len(response) // 4


async def chat_completion(
    db: AsyncSession,
    user_id: int,
    request: ChatCompletionRequest,
) -> ChatCompletionResponse:
    """Generate AI chat completion."""
    # Get session
    session = await get_chat_session(db, request.session_id, user_id)

    if session.status != ChatSessionStatus.ACTIVE:
        raise ValidationError("Session is not active")

    # Check usage limits
    usage = await get_chat_usage(db, user_id)
    if not usage.can_chat:
        raise LimitExceededError(
            f"Monthly message limit exceeded ({usage.messages_this_month}/{usage.messages_limit})"
        )

    # Add user message
    await add_message(
        db,
        request.session_id,
        user_id,
        ChatMessageCreate(content=request.message, role="user"),
    )

    # Build context
    context_messages = await _build_context_messages(db, session)

    # Call LLM
    response_text, tokens_used, model_used = await _call_llm(
        context_messages,
        model_id=DEFAULT_MODEL,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
        stream=request.stream,
    )

    # Add assistant message
    assistant_message = ChatMessage(
        session_id=request.session_id,
        role=ChatMessageRole.ASSISTANT,
        content=response_text,
        tokens_used=tokens_used,
        model_used=model_used,
        metadata={"temperature": request.temperature, "model": model_used},
    )
    db.add(assistant_message)

    # Update session
    session.total_tokens_used += tokens_used
    session.updated_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(assistant_message)

    # Increment usage meter
    from apps.tenant.models import Tenant
    result = await db.execute(select(Tenant).where(Tenant.id == session.tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant:
        tracker = UsageTracker(db)
        await tracker.record_usage(tenant, UsageTracker.METRIC_AI_CHAT_MESSAGES, 1)
        await tracker.record_usage(tenant, UsageTracker.METRIC_AI_CHAT_TOKENS, tokens_used)

    return ChatCompletionResponse(
        message=ChatMessageRead.model_validate(assistant_message),
        session=ChatSessionRead.model_validate(session),
    )


async def chat_completion_stream(
    db: AsyncSession,
    user_id: int,
    request: ChatCompletionRequest,
):
    """Generate streaming AI chat completion."""
    # Get session
    session = await get_chat_session(db, request.session_id, user_id)

    if session.status != ChatSessionStatus.ACTIVE:
        raise ValidationError("Session is not active")

    # Check usage limits
    usage = await get_chat_usage(db, user_id)
    if not usage.can_chat:
        raise LimitExceededError(
            f"Monthly message limit exceeded ({usage.messages_this_month}/{usage.messages_limit})"
        )

    # Add user message
    await add_message(
        db,
        request.session_id,
        user_id,
        ChatMessageCreate(content=request.message, role="user"),
    )

    # Build context
    context_messages = await _build_context_messages(db, session)

    # Stream from the real LLM endpoint when configured, deterministic
    # fallback otherwise — same backend as the non-streaming path.
    from core.config import settings as app_settings

    api_url = (app_settings.llm_api_url or "").strip()
    message_id = uuid.uuid4()
    accumulated = ""
    tokens_used: int | None = None
    stream_aiter = None

    if api_url:
        model_config = get_model_config(DEFAULT_MODEL)
        stream_aiter = _call_llm_http_stream(
            api_url=api_url.rstrip("/"),
            api_key=app_settings.llm_api_key,
            model=app_settings.llm_model or model_config.model_id,
            messages=context_messages,
            temperature=request.temperature,
            max_tokens=model_config.max_tokens,
            timeout=app_settings.llm_timeout_seconds,
        )

    if stream_aiter is None:
        stream_aiter = _llm_stream_fallback(context_messages)

    try:
        async for delta, final_tokens in stream_aiter:
            if delta is None:
                tokens_used = final_tokens
                break
            accumulated += delta
            yield StreamingChatChunk(delta=delta, done=False)
    except Exception as exc:
        logger.warning("Streaming LLM call failed (%s); using fallback", exc)
        accumulated = ""

    if not accumulated:
        async for delta, final_tokens in _llm_stream_fallback(context_messages):
            if delta is None:
                tokens_used = final_tokens
                break
            accumulated += delta
            yield StreamingChatChunk(delta=delta, done=False)

    # Save assistant message after streaming
    if tokens_used is None:
        tokens_used = len(accumulated) // 4
    assistant_message = ChatMessage(
        session_id=request.session_id,
        role=ChatMessageRole.ASSISTANT,
        content=accumulated.strip(),
        tokens_used=tokens_used,
        model_used=DEFAULT_MODEL,
        metadata={"temperature": request.temperature, "model": DEFAULT_MODEL, "streamed": True},
    )
    db.add(assistant_message)
    session.total_tokens_used += tokens_used
    session.updated_at = datetime.now(UTC)

    await db.flush()

    # Final chunk
    yield StreamingChatChunk(delta="", done=True, message_id=message_id, tokens_used=tokens_used)

    # Increment usage meter
    from apps.tenant.models import Tenant
    result = await db.execute(select(Tenant).where(Tenant.id == session.tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant:
        tracker = UsageTracker(db)
        await tracker.record_usage(tenant, UsageTracker.METRIC_AI_CHAT_MESSAGES, 1)
        await tracker.record_usage(tenant, UsageTracker.METRIC_AI_CHAT_TOKENS, tokens_used)


# ---------------------------------------------------------------------------
# RAG Service for Classical Texts
# ---------------------------------------------------------------------------

async def search_classical_texts(
    db: AsyncSession,
    query: str,
    tenant_id: int,
    language: str = "en",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """
    Search classical astrology texts for relevant passages (real RAG).

    Uses the pgvector embedding store when pgvector is available
    (semantic similarity via ``search_classical_texts`` in
    apps.astrologer_marketplace.vector_store), falling back to ILIKE text
    matching. Returns [] when the tenant has no indexed texts, so callers
    can simply skip RAG augmentation.
    """
    try:
        from apps.astrologer_marketplace.vector_store import (
            search_classical_texts as _vs_search,
        )
    except Exception:  # pragma: no cover — import guard
        logger.warning("vector_store unavailable; RAG search disabled")
        return []

    try:
        results = await _vs_search(
            db, query, tenant_id, limit=limit, min_similarity=0.3
        )
    except Exception:
        logger.warning("RAG search failed for tenant %s", tenant_id, exc_info=True)
        return []

    passages: list[dict[str, Any]] = []
    for text, chunk, similarity in results:
        passages.append(
            {
                "source": text.source,
                "book": text.book,
                "chapter": text.chapter,
                "verse": text.verse,
                "title": text.title,
                "content": chunk.chunk_content,
                "relevance": round(float(similarity), 4),
            }
        )
    return passages


async def enhance_prompt_with_rag(
    db: AsyncSession,
    user_message: str,
    tenant_id: int,
    chart_context: dict[str, Any] | None = None,
    language: str = "en",
) -> str:
    """Enhance the system prompt with relevant classical text passages.

    Returns an empty string when no passages are found or the search fails,
    so the prompt is unchanged and chat still works.
    """
    passages = await search_classical_texts(db, user_message, tenant_id, language)

    if not passages:
        return ""

    rag_context = "\n\nRelevant Classical References:\n"
    for p in passages:
        label = ", ".join(
            str(x) for x in [p.get("source"), p.get("chapter"), p.get("verse")] if x
        )
        rag_context += f"- {label}: \"{p['content'][:400]}\"\n"

    return rag_context


# ---------------------------------------------------------------------------
# Chat Usage / Limits
# ---------------------------------------------------------------------------

# Tier limits for AI chat
TIER_CHAT_LIMITS = {
    "free": {
        "messages_per_month": 10,
        "tokens_per_month": 5000,
        "sessions_per_month": 3,
    },
    "basic": {
        "messages_per_month": 100,
        "tokens_per_month": 50000,
        "sessions_per_month": 20,
    },
    "pro": {
        "messages_per_month": 500,
        "tokens_per_month": 250000,
        "sessions_per_month": 100,
    },
    "enterprise": {
        "messages_per_month": 2000,
        "tokens_per_month": 1000000,
        "sessions_per_month": 500,
    },
}


async def get_chat_usage(db: AsyncSession, user_id: int) -> ChatUsageRead:
    """Get current chat usage for a user."""
    from apps.billing.service import get_user_subscription

    sub = await get_user_subscription(db, user_id)
    tier = "free"
    if sub and sub.plan:
        tier = sub.plan.tier.value if hasattr(sub.plan.tier, 'value') else str(sub.plan.tier)

    limits = TIER_CHAT_LIMITS.get(tier, TIER_CHAT_LIMITS["free"])

    # Calculate current month usage
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Count messages this month
    msg_result = await db.execute(
        select(func.count(ChatMessage.id))
        .join(ChatSession)
        .where(
            ChatSession.user_id == user_id,
            ChatMessage.created_at >= month_start,
            ChatMessage.role == ChatMessageRole.USER,
        )
    )
    messages_this_month = msg_result.scalar_one() or 0

    # Count tokens this month
    token_result = await db.execute(
        select(func.coalesce(func.sum(ChatMessage.tokens_used), 0))
        .join(ChatSession)
        .where(
            ChatSession.user_id == user_id,
            ChatMessage.created_at >= month_start,
        )
    )
    tokens_this_month = token_result.scalar_one() or 0

    # Count sessions this month
    sess_result = await db.execute(
        select(func.count(ChatSession.id))
        .where(
            ChatSession.user_id == user_id,
            ChatSession.created_at >= month_start,
        )
    )
    sessions_this_month = sess_result.scalar_one() or 0

    return ChatUsageRead(
        messages_this_month=messages_this_month,
        messages_limit=limits["messages_per_month"],
        tokens_this_month=tokens_this_month,
        tokens_limit=limits["tokens_per_month"],
        sessions_this_month=sessions_this_month,
        sessions_limit=limits["sessions_per_month"],
        tier=tier,
        can_chat=messages_this_month < limits["messages_per_month"],
        limit_exceeded=messages_this_month >= limits["messages_per_month"],
    )


# ---------------------------------------------------------------------------
# Astrologer Booking Service
# ---------------------------------------------------------------------------

async def create_booking(
    db: AsyncSession,
    user_id: int,
    tenant_id: int,
    data: AstrologerBookingCreate,
) -> AstrologerBookingRead:
    """Create a new astrologer booking."""
    # Check feature access
    from apps.tenant.models import Tenant
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise NotFoundError("Tenant not found")

    has_access, _ = await check_feature_access(tenant, FeatureAccess.BOOK_ASTROLOGER, db)
    if not has_access:
        raise ValidationError("Astrologer booking feature not available on current plan")

    # Check if slot is available
    existing = await db.execute(
        select(AstrologerBooking).where(
            AstrologerBooking.astrologer_id == data.astrologer_id,
            AstrologerBooking.scheduled_at == data.scheduled_at,
            AstrologerBooking.status.in_(["pending", "confirmed"]),
        )
    )
    if existing.scalar_one_or_none():
        raise ValidationError("This time slot is already booked")

    booking = AstrologerBooking(
        user_id=user_id,
        tenant_id=tenant_id,
        astrologer_id=data.astrologer_id,
        astrologer_name=data.astrologer_name,
        astrologer_specialization=data.astrologer_specialization,
        scheduled_at=data.scheduled_at,
        duration_minutes=data.duration_minutes,
        timezone=data.timezone,
        price_cents=data.price_cents,
        currency=data.currency,
        user_notes=data.user_notes,
        chart_id=data.chart_id,
        status="pending",
    )
    db.add(booking)
    await db.flush()
    await db.refresh(booking)
    return AstrologerBookingRead.model_validate(booking)


async def get_booking(
    db: AsyncSession,
    booking_id: uuid.UUID,
    user_id: int,
) -> AstrologerBookingRead:
    """Get a booking by ID."""
    result = await db.execute(
        select(AstrologerBooking).where(
            AstrologerBooking.id == booking_id,
            AstrologerBooking.user_id == user_id,
        )
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise NotFoundError("Booking not found")
    return AstrologerBookingRead.model_validate(booking)


async def list_bookings(
    db: AsyncSession,
    user_id: int,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
) -> AstrologerBookingList:
    """List bookings for a user."""
    query = select(AstrologerBooking).where(AstrologerBooking.user_id == user_id)
    if status:
        query = query.where(AstrologerBooking.status == status)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    query = query.order_by(AstrologerBooking.scheduled_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(query)
    bookings = result.scalars().all()

    return AstrologerBookingList(
        items=[AstrologerBookingRead.model_validate(b) for b in bookings],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


async def update_booking(
    db: AsyncSession,
    booking_id: uuid.UUID,
    user_id: int,
    data: AstrologerBookingUpdate,
) -> AstrologerBookingRead:
    """Update a booking."""
    booking = await get_booking(db, booking_id, user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(booking, field, value)

    booking.updated_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(booking)
    return AstrologerBookingRead.model_validate(booking)


async def cancel_booking(
    db: AsyncSession,
    booking_id: uuid.UUID,
    user_id: int,
) -> AstrologerBookingRead:
    """Cancel a booking."""
    booking = await get_booking(db, booking_id, user_id)

    if booking.status in ["completed", "cancelled"]:
        raise ValidationError(f"Cannot cancel booking with status: {booking.status}")

    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(UTC)
    booking.updated_at = datetime.now(UTC)

    await db.flush()
    await db.refresh(booking)
    return AstrologerBookingRead.model_validate(booking)


async def get_available_slots(
    db: AsyncSession,
    astrologer_id: str,
    date: datetime,
    duration_minutes: int = 30,
) -> list[datetime]:
    """Get available time slots for an astrologer on a given date.

    Delegates to the marketplace service's real schedule-driven
    implementation to avoid duplication.
    """
    from apps.astrologer_marketplace.service import get_available_slots as _marketplace_slots

    slots = await _marketplace_slots(
        db,
        uuid.UUID(astrologer_id) if isinstance(astrologer_id, str) else astrologer_id,
        date,
        duration_minutes,
    )
    return [s.start_time for s in slots]
