"""Fix User.tenant_id to be Integer FK referencing tenants.id.

Revision ID: 009
Revises: 008
Create Date: 2026-12-01
"""

import sqlalchemy as sa

from alembic import op

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade():
    # ── Drop RLS policy that depends on tenant_id column ───────────────────────
    op.execute("DROP POLICY IF EXISTS users_tenant_isolation ON users;")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY;")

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

    # ── Re-enable RLS with updated policy ──────────────────────────────────────
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY;")
    op.execute("""
        CREATE POLICY users_tenant_isolation ON users
            FOR ALL
            USING (
                is_super_admin() OR
                id = current_user_id() OR
                tenant_id = current_tenant_id()
            )
            WITH CHECK (
                is_super_admin() OR
                id = current_user_id() OR
                tenant_id = current_tenant_id()
            );
    """)


def downgrade():
    # ── Drop RLS policy ────────────────────────────────────────────────────────
    op.execute("DROP POLICY IF EXISTS users_tenant_isolation ON users;")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY;")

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

    # ── Re-enable RLS with original policy ─────────────────────────────────────
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY;")
    op.execute("""
        CREATE POLICY users_tenant_isolation ON users
            FOR ALL
            USING (
                is_super_admin() OR
                id = current_user_id() OR
                tenant_id = current_tenant_id()::text
            )
            WITH CHECK (
                is_super_admin() OR
                id = current_user_id() OR
                tenant_id = current_tenant_id()::text
            );
    """)
