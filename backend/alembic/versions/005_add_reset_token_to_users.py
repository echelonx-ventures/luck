"""add reset_token and reset_token_expires_at to users.

Revision ID: 005
Revises: 004
Create Date: 2024-06-01
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("reset_token", sa.String(128), nullable=True, index=True),
    )
    op.add_column(
        "users",
        sa.Column(
            "reset_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column("users", "reset_token_expires_at")
    op.drop_column("users", "reset_token")