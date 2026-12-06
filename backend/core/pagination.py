"""Pagination support for list endpoints."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response wrapper."""

    items: list[T]
    total: int = Field(..., description="Total number of items matching the query")
    page: int = Field(..., description="Current page number (1-based)")
    per_page: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")

    @classmethod
    def create(
        cls,
        items: list[T],
        total: int,
        page: int,
        per_page: int,
    ) -> PaginatedResponse[T]:
        total_pages = (total + per_page - 1) // per_page if total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
        )


def slice_items(items: Sequence[T], page: int, per_page: int) -> Sequence[T]:
    """Return the slice for the given page/per_page."""
    start = (page - 1) * per_page
    return items[start : start + per_page]
