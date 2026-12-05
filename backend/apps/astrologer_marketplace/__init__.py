"""Astrologer Marketplace - MCP server, vector store, and classical text indexing."""

from .models import Astrologer, AstrologerSchedule, AstrologerReview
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
]

if _HAS_MCP:
    __all__.extend(["mcp_server", "get_astrologer_tools"])