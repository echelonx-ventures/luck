"""Merge RLS join-tables branch with 2FA columns branch.

Revision ID: 014_merge_heads
Revises: 012_rls_join, 013_add_2fa
Create Date: 2026-12-08
"""
from typing import Sequence, Union

# revision identifiers, used by Alembic.
revision: str = "014_merge_heads"
down_revision: Union[str, Sequence[str], None] = ("012_rls_join", "013_add_2fa")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Pure merge revision — both branches are already applied on databases
    # stamped at either head; no schema changes here.
    pass


def downgrade() -> None:
    # Migrations are not individually downgraded in this project's flow.
    pass