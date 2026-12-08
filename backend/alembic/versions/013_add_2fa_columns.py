"""Add 2FA TOTP columns to users table.

Revision ID: 013_add_2fa_columns
Revises: 51826078cffd
Create Date: 2026-12-08
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "013_add_2fa"
down_revision: Union[str, None] = "51826078cffd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_secret", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column("two_fa_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("users", "two_fa_enabled")
    op.drop_column("users", "totp_secret")