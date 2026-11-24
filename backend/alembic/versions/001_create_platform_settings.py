"""create platform_settings table.

Revision ID: 001_create_platform_settings
Revises: 
Create Date: 2026-01-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers
revision: str = "001_create_platform_settings"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "platform_settings",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("key", sa.String(255), nullable=False),
        sa.Column("value", sa.Text, nullable=True),
        sa.Column("encrypted_value", sa.Text, nullable=True),
        sa.Column(
            "category",
            sa.Enum(
                "system", "smtp", "api", "astrology", "stripe", "localization",
                "security", "limits", "ui", "integrations", name="settingcategory"
            ),
            nullable=False,
            default="system",
        ),
        sa.Column("is_secret", sa.Boolean, nullable=False, default=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("key", name="uq_platform_settings_key"),
    )


def downgrade() -> None:
    op.drop_table("platform_settings")
    # The enum type is dropped when the table is dropped in Postgres.
