"""Astrologer Marketplace - MCP server, vector store, and classical text indexing."""

from .indexing import (
    CLASSICAL_TEXTS_SEED,
    TextSegment,
    full_reindex,
    index_new_texts,
    load_texts_from_directory,
    load_texts_from_json,
    parse_chapter_text,
    parse_sanskrit_verse,
    seed_classical_texts,
)
from .models import (
    _HAS_PGVECTOR,
    Astrologer,
    AstrologerEmbedding,
    AstrologerReview,
    AstrologerSchedule,
    AstrologerStatus,
    ClassicalText,
    ClassicalTextEmbedding,
    Specialization,
)
from .schemas import (
    AstrologerCreate,
    AstrologerList,
    AstrologerRead,
    AstrologerReviewCreate,
    AstrologerReviewRead,
    AstrologerScheduleCreate,
    AstrologerScheduleRead,
    AstrologerUpdate,
)
from .service import (
    create_astrologer,
    create_review,
    create_schedule,
    delete_astrologer,
    get_astrologer,
    get_available_slots,
    list_astrologers,
    list_reviews,
    update_astrologer,
)
from .vector_store import (
    build_rag_context,
    compute_content_hash,
    create_astrologer_embedding,
    create_classical_text_embeddings,
    generate_embedding,
    get_embedding_dimension,
    rebuild_all_astrologer_embeddings,
    rebuild_all_classical_text_embeddings,
    search_astrologers_by_embedding,
    search_classical_texts,
)

# Optional MCP server import (requires mcp package)
try:
    from .mcp_server import get_astrologer_tools, mcp_server
    _HAS_MCP = True
except ImportError:
    mcp_server = None
    get_astrologer_tools = None
    _HAS_MCP = False

__all__ = [
    "CLASSICAL_TEXTS_SEED",
    "_HAS_PGVECTOR",
    "Astrologer",
    "AstrologerCreate",
    "AstrologerEmbedding",
    "AstrologerList",
    "AstrologerRead",
    "AstrologerReview",
    "AstrologerReviewCreate",
    "AstrologerReviewRead",
    "AstrologerSchedule",
    "AstrologerScheduleCreate",
    "AstrologerScheduleRead",
    "AstrologerStatus",
    "AstrologerUpdate",
    "ClassicalText",
    "ClassicalTextEmbedding",
    "Specialization",
    "TextSegment",
    "build_rag_context",
    "compute_content_hash",
    "create_astrologer",
    "create_astrologer_embedding",
    "create_classical_text_embeddings",
    "create_review",
    "create_schedule",
    "delete_astrologer",
    "full_reindex",
    "generate_embedding",
    "get_astrologer",
    "get_available_slots",
    "get_embedding_dimension",
    "index_new_texts",
    "list_astrologers",
    "list_reviews",
    "load_texts_from_directory",
    "load_texts_from_json",
    "parse_chapter_text",
    "parse_sanskrit_verse",
    "rebuild_all_astrologer_embeddings",
    "rebuild_all_classical_text_embeddings",
    "search_astrologers_by_embedding",
    "search_classical_texts",
    "seed_classical_texts",
    "update_astrologer",
]

if _HAS_MCP:
    __all__.extend(["get_astrologer_tools", "mcp_server"])
