"""add_default_language_to_tenants

Revision ID: 51826078cffd
Revises: 009
Create Date: 2026-12-06 13:47:16.628187+00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '51826078cffd'
down_revision: Union[str, None] = '009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add default_language column to tenants table
    op.add_column('tenants', sa.Column('default_language', sa.String(10), nullable=False, server_default='en'))


def downgrade() -> None:
    # Remove default_language column from tenants table
    op.drop_column('tenants', 'default_language')
