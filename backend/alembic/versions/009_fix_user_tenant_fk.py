"""Fix User.tenant_id to be Integer FK referencing tenants.id.

Revision ID: 009
Revises: 008
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa


revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade():
    # ── Add new integer column for tenant FK ───────────────────────────────────
    op.add_column("users", sa.Column("tenant_id_int", sa.Integer(), nullable=True))

    # ── Populate tenant_id_int by joining on slug ──────────────────────────────
    op.execute("""
        UPDATE users
        SET tenant_id_int = tenants.id
        FROM tenants
        WHERE users.tenant_id = tenants.slug
    """)

    # ── Add foreign key constraint ─────────────────────────────────────────────
    op.create_foreign_key(
        "fk_users_tenant_id",
        "users",
        "tenants",
        ["tenant_id_int"],
        ["id"],
        ondelete="SET NULL"
    )

    # ── Drop old tenant_id column and rename new one ──────────────────────────
    op.drop_column("users", "tenant_id")
    op.alter_column("users", "tenant_id_int", new_column_name="tenant_id")

    # ── Create index on tenant_id ──────────────────────────────────────────────
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"])


def downgrade():
    # ── Drop foreign key and index ─────────────────────────────────────────────
    op.drop_constraint("fk_users_tenant_id", "users", type_="foreignkey")
    op.drop_index("ix_users_tenant_id", table_name="users")

    # ── Add old string column back ─────────────────────────────────────────────
    op.add_column("users", sa.Column("tenant_id_old", sa.String(100), nullable=True))

    # ── Populate old column from FK ────────────────────────────────────────────
    op.execute("""
        UPDATE users
        SET tenant_id_old = tenants.slug
        FROM tenants
        WHERE users.tenant_id = tenants.id
    """)

    # ── Drop FK column and rename old one back ────────────────────────────────
    op.drop_column("users", "tenant_id")
    op.alter_column("users", "tenant_id_old", new_column_name="tenant_id")