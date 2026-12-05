"""Astrologer Marketplace - MCP server, vector store, and classical text indexing."""

from .models import (
    Astrologer,
    AstrologerSchedule,
    AstrologerReview,
    AstrologerStatus,
    Specialization,
    AstrologerEmbedding,
    ClassicalText,
    ClassicalTextEmbedding,
    _HAS_PGVECTOR,
)
from .schemas import (
    AstrologerCreate,
    AstrologerUpdate,
    AstrologerRead,
    AstrologerList,
    AstrologerScheduleCreate,
    AstrologerScheduleRead,
    AstrologerReviewCreate,
    AstrologerReviewRead,
)
from .service import (
    create_astrologer,
    get_astrologer,
    list_astrologers,
    update_astrologer,
    delete_astrologer,
    create_schedule,
    get_available_slots,
    create_review,
    list_reviews,
)
from .vector_store import (
    generate_embedding,
    compute_content_hash,
    create_astrologer_embedding,
    search_astrologers_by_embedding,
    rebuild_all_astrologer_embeddings,
    create_classical_text_embeddings,
    search_classical_texts,
    rebuild_all_classical_text_embeddings,
    build_rag_context,
    get_embedding_dimension,
)
from .indexing import (
    TextSegment,
    CLASSICAL_TEXTS_SEED,
    seed_classical_texts,
    load_texts_from_json,
    load_texts_from_directory,
    parse_sanskrit_verse,
    parse_chapter_text,
    index_new_texts,
    full_reindex,
)

# Optional MCP server import (requires mcp package)
try:
    from .mcp_server import mcp_server, get_astrologer_tools
    _HAS_MCP = True
except ImportError:
    mcp_server = None
    get_astrologer_tools = None
    _HAS_MCP = False

__all__ = [
    "Astrologer",
    "AstrologerSchedule",
    "AstrologerReview",
    "AstrologerStatus",
    "Specialization",
    "AstrologerEmbedding",
    "ClassicalText",
    "ClassicalTextEmbedding",
    "_HAS_PGVECTOR",
    "AstrologerCreate",
    "AstrologerUpdate",
    "AstrologerRead",
    "AstrologerList",
    "AstrologerScheduleCreate",
    "AstrologerScheduleRead",
    "AstrologerReviewCreate",
    "AstrologerReviewRead",
    "create_astrologer",
    "get_astrologer",
    "list_astrologers",
    "update_astrologer",
    "delete_astrologer",
    "create_schedule",
    "get_available_slots",
    "create_review",
    "list_reviews",
    "generate_embedding",
    "compute_content_hash",
    "create_astrologer_embedding",
    "search_astrologers_by_embedding",
    "rebuild_all_astrologer_embeddings",
    "create_classical_text_embeddings",
    "search_classical_texts",
    "rebuild_all_classical_text_embeddings",
    "build_rag_context",
    "get_embedding_dimension",
    "TextSegment",
    "CLASSICAL_TEXTS_SEED",
    "seed_classical_texts",
    "load_texts_from_json",
    "load_texts_from_directory",
    "parse_sanskrit_verse",
    "parse_chapter_text",
    "index_new_texts",
    "full_reindex",
]

if _HAS_MCP:
    __all__.extend(["mcp_server", "get_astrologer_tools"])