"""Add RLS policies for webhook_deliveries, astrologer_schedules, astrologer_reviews.

Revision ID: 012_rls_join_tables
Revises: 010_rls_remaining
Create Date: 2026-12-08 16:00:00.000000

These tables don't have tenant_id directly; they join through a parent table:
- webhook_deliveries → webhook_endpoints (has tenant_id)
- astrologer_schedules → astrologers (has tenant_id)
- astrologer_reviews → astrologers (has tenant_id)

Uses the helper functions from migration 008: is_super_admin(), current_tenant_id().
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "012_rls_join"
down_revision = "010_rls_remaining"
branch_labels = None
depends_on = None


def upgrade():
    # webhook_deliveries: join through webhook_endpoints
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'webhook_deliveries') THEN
                EXECUTE 'ALTER TABLE webhook_deliveries ENABLE ROW LEVEL SECURITY;';
                EXECUTE '
                    CREATE POLICY webhook_deliveries_tenant_isolation ON webhook_deliveries
                        FOR ALL
                        USING (
                            is_super_admin() OR
                            endpoint_id IN (
                                SELECT id FROM webhook_endpoints
                                WHERE tenant_id = current_tenant_id()
                            )
                        )
                        WITH CHECK (
                            is_super_admin() OR
                            endpoint_id IN (
                                SELECT id FROM webhook_endpoints
                                WHERE tenant_id = current_tenant_id()
                            )
                        );
                ';
            END IF;
        END
        $$;
    """)

    # astrologer_schedules: join through astrologers
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'astrologer_schedules') THEN
                EXECUTE 'ALTER TABLE astrologer_schedules ENABLE ROW LEVEL SECURITY;';
                EXECUTE '
                    CREATE POLICY astrologer_schedules_tenant_isolation ON astrologer_schedules
                        FOR ALL
                        USING (
                            is_super_admin() OR
                            astrologer_id IN (
                                SELECT id FROM astrologers
                                WHERE tenant_id = current_tenant_id()
                            )
                        )
                        WITH CHECK (
                            is_super_admin() OR
                            astrologer_id IN (
                                SELECT id FROM astrologers
                                WHERE tenant_id = current_tenant_id()
                            )
                        );
                ';
            END IF;
        END
        $$;
    """)

    # astrologer_reviews: join through astrologers
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'astrologer_reviews') THEN
                EXECUTE 'ALTER TABLE astrologer_reviews ENABLE ROW LEVEL SECURITY;';
                EXECUTE '
                    CREATE POLICY astrologer_reviews_tenant_isolation ON astrologer_reviews
                        FOR ALL
                        USING (
                            is_super_admin() OR
                            astrologer_id IN (
                                SELECT id FROM astrologers
                                WHERE tenant_id = current_tenant_id()
                            )
                        )
                        WITH CHECK (
                            is_super_admin() OR
                            astrologer_id IN (
                                SELECT id FROM astrologers
                                WHERE tenant_id = current_tenant_id()
                            )
                        );
                ';
            END IF;
        END
        $$;
    """)


def downgrade():
    # Explicit per-table blocks — no string interpolation (SEC020 compliant)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'webhook_deliveries') THEN
                EXECUTE 'DROP POLICY IF EXISTS webhook_deliveries_tenant_isolation ON webhook_deliveries;';
                EXECUTE 'ALTER TABLE webhook_deliveries DISABLE ROW LEVEL SECURITY;';
            END IF;
        END
        $$;
    """)

    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'astrologer_schedules') THEN
                EXECUTE 'DROP POLICY IF EXISTS astrologer_schedules_tenant_isolation ON astrologer_schedules;';
                EXECUTE 'ALTER TABLE astrologer_schedules DISABLE ROW LEVEL SECURITY;';
            END IF;
        END
        $$;
    """)

    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'astrologer_reviews') THEN
                EXECUTE 'DROP POLICY IF EXISTS astrologer_reviews_tenant_isolation ON astrologer_reviews;';
                EXECUTE 'ALTER TABLE astrologer_reviews DISABLE ROW LEVEL SECURITY;';
            END IF;
        END
        $$;
    """)