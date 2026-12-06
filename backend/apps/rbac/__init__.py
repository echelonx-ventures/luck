"""RBAC package — public API."""

from __future__ import annotations

from . import models  # noqa: F401 – ensure models are importable for metadata reflection
from .router import router as _router
from .service import create_default_roles as _create_default_roles


def get_rbac_router():
    """Return the RBAC FastAPI router."""
    return _router


def create_default_roles(db):
    """Seed the default roles and permissions into the database."""
    return _create_default_roles(db)
