"""Add RLS policies for remaining tenant-scoped tables.

Revision ID: 010_rls_remaining
Revises: 011
Create Date: 2026-12-06 15:00:00.000000

Enables Row-Level Security on the remaining multi-tenant tables that were
not covered by migration 008: chat_sessions, chat_messages, astrologers,
astrologer_bookings, astrologer_embeddings, classical_texts,
classical_text_embeddings, invoices, payments, subscriptions, usage_records,
report_jobs, webhook_endpoints, data_retention_policies, purge_logs.

Each table gets a tenant-isolation policy using the helper functions from
migration 008: is_super_admin(), current_tenant_id(), current_user_id().

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "010_rls_remaining"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade():
    # Helper functions already created in 008; do NOT recreate them here
    # to avoid dependency issues during downgrade
    pass

    # Tables that use tenant_id column for isolation
    tenant_tables = [
        "chat_sessions",
        "astrologers",
        "astrologer_bookings",
        "astrologer_embeddings",
        "classical_texts",
        "classical_text_embeddings",
        "invoices",
        "payments",
        "subscriptions",
        "usage_records",
        "report_jobs",
        "webhook_endpoints",
        "data_retention_policies",
        "purge_logs",
    ]

    for table in tenant_tables:
        # Only add RLS if table exists (tables may be created by SQLAlchemy metadata.create_all)
        op.execute(f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = '{table}') THEN
                    EXECUTE 'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;';
                    EXECUTE '
                        CREATE POLICY {table}_tenant_isolation ON {table}
                            FOR ALL
                            USING (
                                is_super_admin() OR
                                tenant_id = current_tenant_id()
                            )
                            WITH CHECK (
                                is_super_admin() OR
                                tenant_id = current_tenant_id()
                            );
                    ';
                END IF;
            END
            $$;
        """)

    # chat_messages: join through chat_sessions to check tenant
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'chat_messages') THEN
                EXECUTE 'ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY;';
                EXECUTE '
                    CREATE POLICY chat_messages_tenant_isolation ON chat_messages
                        FOR ALL
                        USING (
                            is_super_admin() OR
                            session_id IN (
                                SELECT id FROM chat_sessions
                                WHERE tenant_id = current_tenant_id()
                            )
                        )
                        WITH CHECK (
                            is_super_admin() OR
                            session_id IN (
                                SELECT id FROM chat_sessions
                                WHERE tenant_id = current_tenant_id()
                            )
                        );
                ';
            END IF;
        END
        $$;
    """)

    # user_consents: uses user_id + tenant_id
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'user_consents') THEN
                EXECUTE 'ALTER TABLE user_consents ENABLE ROW LEVEL SECURITY;';
                EXECUTE '
                    CREATE POLICY user_consents_tenant_isolation ON user_consents
                        FOR ALL
                        USING (
                            is_super_admin() OR
                            tenant_id = current_tenant_id()
                        )
                        WITH CHECK (
                            is_super_admin() OR
                            tenant_id = current_tenant_id()
                        );
                ';
            END IF;
        END
        $$;
    """)


def downgrade():
    # Drop all policies and disable RLS (conditional on table existence)
    tables = [
        "chat_sessions",
        "chat_messages",
        "astrologers",
        "astrologer_bookings",
        "astrologer_embeddings",
        "classical_texts",
        "classical_text_embeddings",
        "invoices",
        "payments",
        "subscriptions",
        "usage_records",
        "report_jobs",
        "webhook_endpoints",
        "data_retention_policies",
        "purge_logs",
        "user_consents",
    ]

    for table in tables:
        op.execute(f"""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = '{table}') THEN
                    EXECUTE 'DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};';
                    EXECUTE 'ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;';
                END IF;
            END
            $$;
        """)