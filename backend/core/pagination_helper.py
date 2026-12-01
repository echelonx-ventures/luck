"""Paginated query helpers for SQLAlchemy async sessions."""

from __future__ import annotations

from typing import Any, Generic, TypeVar
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from core.pagination import PaginatedResponse

T = TypeVar("T", bound=DeclarativeBase)


async def paginate(
    db: AsyncSession,
    model: type[T],
    page: int,
    per_page: int,
    **filters: Any,
) -> PaginatedResponse[Any]:
    """Run a paginated query on *model* with optional WHERE filters.

    Returns a ``PaginatedResponse`` with the items, total and page metadata.
    """
    query = select(model).filter_by(**filters)
    # Total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Page data
    offset = (page - 1) * per_page
    query = query.offset(offset).limit(per_page)
    result = await db.execute(query)
    rows = result.scalars().all()

    # Convert ORM objects to dicts for serialization
    items = [row.to_dict() if hasattr(row, "to_dict") else {} for row in rows]

    return PaginatedResponse.create(items, total, page, per_page)
