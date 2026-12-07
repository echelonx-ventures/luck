"""Vector store service for Astrologer Marketplace (M3: pgvector + embedding model).

Provides:
- Embedding generation using sentence-transformers
- Astrologer profile embeddings for semantic search
- Classical text embeddings for RAG
- Similarity search functions
"""

from __future__ import annotations

import hashlib
import uuid

from apps.astrologer_marketplace.models import (
    _HAS_PGVECTOR,
    Astrologer,
    AstrologerEmbedding,
    ClassicalText,
    ClassicalTextEmbedding,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# ---------------------------------------------------------------------------
# Embedding Model (Lazy Loading)
# ---------------------------------------------------------------------------

_embedding_model = None
_embedding_model_name = "sentence-transformers/all-MiniLM-L6-v2"  # 768 dimensions


def _get_embedding_model():
    """Lazy-load the embedding model."""
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            _embedding_model = SentenceTransformer(_embedding_model_name)
        except ImportError as err:
            raise RuntimeError(
                "sentence-transformers not installed. "
                "Install with: pip install sentence-transformers"
            ) from err
    return _embedding_model


def get_embedding_dimension() -> int:
    """Get the embedding dimension for the current model."""
    return 768  # all-MiniLM-L6-v2


def generate_embedding(text: str) -> list[float]:
    """Generate embedding for a text string."""
    model = _get_embedding_model()
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tolist()


def compute_content_hash(text: str) -> str:
    """Compute SHA256 hash of content for change detection."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Astrologer Embeddings
# ---------------------------------------------------------------------------

def _build_astrologer_content(astrologer: Astrologer) -> str:
    """Build searchable content from astrologer profile."""
    parts = [
        astrologer.display_name,
        astrologer.bio or "",
        " ".join(astrologer.certifications or []),
        astrologer.education or "",
        " ".join(astrologer.languages or []),
        astrologer.primary_specialization.value,
        " ".join(astrologer.specializations or []),
    ]
    return " ".join(filter(None, parts))


async def create_astrologer_embedding(
    db: AsyncSession,
    astrologer_id: uuid.UUID,
    tenant_id: int,
    force: bool = False,
) -> AstrologerEmbedding | None:
    """Create or update embedding for an astrologer profile."""
    # Get astrologer
    result = await db.execute(
        select(Astrologer).where(Astrologer.id == astrologer_id)
    )
    astrologer = result.scalar_one_or_none()
    if not astrologer:
        return None

    content = _build_astrologer_content(astrologer)
    content_hash = compute_content_hash(content)

    # Check if embedding exists and is up to date
    existing_result = await db.execute(
        select(AstrologerEmbedding).where(
            AstrologerEmbedding.astrologer_id == astrologer_id
        )
    )
    existing = existing_result.scalar_one_or_none()

    if existing and not force and existing.content_hash == content_hash:
        return existing  # No change needed

    embedding_vector = generate_embedding(content)

    if existing:
        existing.embedding = embedding_vector
        existing.content_hash = content_hash
        existing.model_name = _embedding_model_name
        existing.updated_at = func.now()
        await db.flush()
        return existing
    else:
        new_embedding = AstrologerEmbedding(
            astrologer_id=astrologer_id,
            tenant_id=tenant_id,
            embedding=embedding_vector,
            model_name=_embedding_model_name,
            content_hash=content_hash,
        )
        db.add(new_embedding)
        await db.flush()
        return new_embedding


async def search_astrologers_by_embedding(
    db: AsyncSession,
    query: str,
    tenant_id: int,
    limit: int = 10,
    min_similarity: float = 0.3,
) -> list[tuple[Astrologer, float]]:
    """Search astrologers by semantic similarity using pgvector.

    Returns list of (astrologer, similarity_score) tuples.
    """
    if not _HAS_PGVECTOR:
        # Fallback: text search
        search_term = f"%{query}%"
        result = await db.execute(
            select(Astrologer).where(
                Astrologer.tenant_id == tenant_id,
                Astrologer.status == "active",
                Astrologer.is_available,
            ).where(
                (Astrologer.display_name.ilike(search_term)) |
                (Astrologer.bio.ilike(search_term)) |
                (Astrologer.primary_specialization.cast(str).ilike(search_term))
            ).limit(limit)
        )
        return [(a, 1.0) for a in result.scalars().all()]

    query_embedding = generate_embedding(query)

    # Use pgvector cosine similarity (1 - cosine distance)
    result = await db.execute(
        select(
            Astrologer,
            AstrologerEmbedding.embedding.cosine_distance(query_embedding).label(
                "distance"
            ),
        )
        .join(AstrologerEmbedding, Astrologer.id == AstrologerEmbedding.astrologer_id)
        .where(
            Astrologer.tenant_id == tenant_id,
            Astrologer.status == "active",
            Astrologer.is_available,
            AstrologerEmbedding.tenant_id == tenant_id,
        )
        .order_by("distance")
        .limit(limit)
    )

    results = []
    for astrologer, distance in result.all():
        similarity = 1.0 - float(distance)
        if similarity >= min_similarity:
            results.append((astrologer, similarity))

    return results


async def rebuild_all_astrologer_embeddings(
    db: AsyncSession,
    tenant_id: int,
    batch_size: int = 50,
) -> int:
    """Rebuild all astrologer embeddings for a tenant.

    Returns number of embeddings created/updated.
    """
    result = await db.execute(
        select(Astrologer).where(
            Astrologer.tenant_id == tenant_id,
            Astrologer.status == "active",
        )
    )
    astrologers = result.scalars().all()

    count = 0
    for astrologer in astrologers:
        await create_astrologer_embedding(db, astrologer.id, tenant_id, force=True)
        count += 1

    await db.commit()
    return count


# ---------------------------------------------------------------------------
# Classical Text Embeddings (RAG)
# ---------------------------------------------------------------------------

async def create_classical_text_embeddings(
    db: AsyncSession,
    text_id: uuid.UUID,
    tenant_id: int,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
    force: bool = False,
) -> list[ClassicalTextEmbedding]:
    """Create embeddings for a classical text by chunking.

    Returns list of created embeddings.
    """
    result = await db.execute(
        select(ClassicalText).where(ClassicalText.id == text_id)
    )
    text = result.scalar_one_or_none()
    if not text:
        return []

    # Check if embeddings exist and are up to date
    existing_result = await db.execute(
        select(ClassicalTextEmbedding).where(
            ClassicalTextEmbedding.text_id == text_id
        )
    )
    existing = existing_result.scalars().all()

    content_hash = compute_content_hash(text.content)
    if existing and not force and existing[0].content_hash == content_hash:
        return existing

    # Delete existing embeddings if forcing
    if force and existing:
        for emb in existing:
            await db.delete(emb)
        await db.flush()

    # Chunk the content
    chunks = _chunk_text(text.content, chunk_size, chunk_overlap)
    embeddings = []

    for i, chunk in enumerate(chunks):
        chunk_hash = compute_content_hash(chunk)
        embedding_vector = generate_embedding(chunk)

        embedding = ClassicalTextEmbedding(
            text_id=text_id,
            tenant_id=tenant_id,
            chunk_index=i,
            chunk_content=chunk,
            embedding=embedding_vector,
            model_name=_embedding_model_name,
            content_hash=chunk_hash,
        )
        db.add(embedding)
        embeddings.append(embedding)

    await db.flush()
    return embeddings


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into overlapping chunks by character count."""
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))

        # Try to break at a sentence boundary
        if end < len(text):
            # Look for sentence end within the last 100 chars
            search_start = max(start + chunk_size - 100, start)
            for punct in [". ", "। ", "? ", "! "]:
                idx = text.rfind(punct, search_start, end)
                if idx != -1:
                    end = idx + len(punct)
                    break

        chunks.append(text[start:end].strip())
        start = end - overlap

    return [c for c in chunks if c]


async def search_classical_texts(
    db: AsyncSession,
    query: str,
    tenant_id: int,
    limit: int = 5,
    min_similarity: float = 0.3,
    source_filter: str | None = None,
) -> list[tuple[ClassicalText, ClassicalTextEmbedding, float]]:
    """Search classical texts by semantic similarity for RAG.

    Returns list of (text, embedding_chunk, similarity_score) tuples.
    """
    if not _HAS_PGVECTOR:
        # Fallback: text search
        search_term = f"%{query}%"
        query_builder = select(ClassicalText, ClassicalTextEmbedding).join(
            ClassicalTextEmbedding, ClassicalText.id == ClassicalTextEmbedding.text_id
        ).where(
            ClassicalText.tenant_id == tenant_id,
            ClassicalTextEmbedding.tenant_id == tenant_id,
        )
        if source_filter:
            query_builder = query_builder.where(ClassicalText.source == source_filter)
        query_builder = query_builder.where(
            (ClassicalText.content.ilike(search_term)) |
            (ClassicalTextEmbedding.chunk_content.ilike(search_term))
        ).limit(limit)

        result = await db.execute(query_builder)
        return [(text, emb, 1.0) for text, emb in result.all()]

    query_embedding = generate_embedding(query)

    # Use pgvector cosine similarity
    query_builder = (
        select(
            ClassicalText,
            ClassicalTextEmbedding,
            ClassicalTextEmbedding.embedding.cosine_distance(query_embedding).label(
                "distance"
            ),
        )
        .join(ClassicalTextEmbedding, ClassicalText.id == ClassicalTextEmbedding.text_id)
        .where(
            ClassicalText.tenant_id == tenant_id,
            ClassicalTextEmbedding.tenant_id == tenant_id,
        )
    )
    if source_filter:
        query_builder = query_builder.where(ClassicalText.source == source_filter)

    query_builder = query_builder.order_by("distance").limit(limit)

    result = await db.execute(query_builder)

    results = []
    for text, embedding, distance in result.all():
        similarity = 1.0 - float(distance)
        if similarity >= min_similarity:
            results.append((text, embedding, similarity))

    return results


async def rebuild_all_classical_text_embeddings(
    db: AsyncSession,
    tenant_id: int,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> int:
    """Rebuild all classical text embeddings for a tenant.

    Returns number of chunks embedded.
    """
    result = await db.execute(
        select(ClassicalText).where(ClassicalText.tenant_id == tenant_id)
    )
    texts = result.scalars().all()

    total_chunks = 0
    for text in texts:
        embeddings = await create_classical_text_embeddings(
            db, text.id, tenant_id, chunk_size, chunk_overlap, force=True
        )
        total_chunks += len(embeddings)

    await db.commit()
    return total_chunks


# ---------------------------------------------------------------------------
# RAG Context Building
# ---------------------------------------------------------------------------

async def build_rag_context(
    db: AsyncSession,
    query: str,
    tenant_id: int,
    max_chunks: int = 3,
    sources: list[str] | None = None,
) -> str:
    """Build RAG context from classical texts for a query.

    Returns formatted context string for LLM prompt.
    """
    if sources:
        all_chunks = []
        for source in sources:
            chunks = await search_classical_texts(
                db, query, tenant_id, limit=max_chunks, source_filter=source
            )
            all_chunks.extend(chunks)
        # Sort by similarity and take top
        all_chunks.sort(key=lambda x: x[2], reverse=True)
        chunks = all_chunks[:max_chunks]
    else:
        chunks = await search_classical_texts(db, query, tenant_id, limit=max_chunks)

    if not chunks:
        return ""

    context_parts = ["=== Classical Astrology References ==="]
    for text, embedding, similarity in chunks:
        source_label = f"[{text.source}"
        if text.book:
            source_label += f" - {text.book}"
        if text.chapter:
            source_label += f", Ch. {text.chapter}"
        if text.verse:
            source_label += f", V. {text.verse}"
        source_label += f"] (relevance: {similarity:.2f})"

        context_parts.append(f"\n{source_label}")
        context_parts.append(embedding.chunk_content)

    return "\n".join(context_parts)
