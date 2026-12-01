"""enable row-level security (RLS) policies for multi-tenant isolation.

Revision ID: 008
Revises: 007
Create Date: 2026-12-01
"""

from alembic import op
import sqlalchemy as sa

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade():
    # Create helper function to get current tenant ID from session
    op.execute("""
        CREATE OR REPLACE FUNCTION current_tenant_id() RETURNS integer AS $$
        BEGIN
            -- Try to get tenant from session variable (set by middleware)
            IF current_setting('app.current_tenant_id', true) IS NOT NULL THEN
                RETURN current_setting('app.current_tenant_id')::integer;
            END IF;
            -- Fallback to default tenant (id=1)
            RETURN 1;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)

    # Create helper function to get current user ID from session
    op.execute("""
        CREATE OR REPLACE FUNCTION current_user_id() RETURNS integer AS $$
        BEGIN
            IF current_setting('app.current_user_id', true) IS NOT NULL THEN
                RETURN current_setting('app.current_user_id')::integer;
            END IF;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)

    # Create helper function to check if current user is super_admin
    op.execute("""
        CREATE OR REPLACE FUNCTION is_super_admin() RETURNS boolean AS $$
        DECLARE
            v_role text;
        BEGIN
            IF current_setting('app.current_user_role', true) IS NOT NULL THEN
                v_role := current_setting('app.current_user_role');
                RETURN v_role = 'super_admin';
            END IF;
            RETURN false;
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)

    # ── Enable RLS on users table ─────────────────────────────────────────────
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY;")

    # Users: users can see themselves, admins can see users in their tenant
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

    # ── Enable RLS on tenants table ───────────────────────────────────────────
    op.execute("ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;")

    # Tenants: super_admin sees all, users see their own tenant
    op.execute("""
        CREATE POLICY tenants_tenant_isolation ON tenants
            FOR ALL
            USING (
                is_super_admin() OR
                id = current_tenant_id()
            )
            WITH CHECK (
                is_super_admin() OR
                id = current_tenant_id()
            );
    """)

    # ── Enable RLS on refresh_tokens table ────────────────────────────────────
    op.execute("ALTER TABLE refresh_tokens ENABLE ROW LEVEL SECURITY;")

    # Refresh tokens: only the owning user (or super_admin) can see their tokens
    op.execute("""
        CREATE POLICY refresh_tokens_tenant_isolation ON refresh_tokens
            FOR ALL
            USING (
                is_super_admin() OR
                user_id = current_user_id()
            )
            WITH CHECK (
                is_super_admin() OR
                user_id = current_user_id()
            );
    """)

    # ── Enable RLS on birth_charts table ──────────────────────────────────────
    op.execute("ALTER TABLE birth_charts ENABLE ROW LEVEL SECURITY;")

    # Birth charts: users see their own, admins see all in tenant
    op.execute("""
        CREATE POLICY birth_charts_tenant_isolation ON birth_charts
            FOR ALL
            USING (
                is_super_admin() OR
                user_id = current_user_id() OR
                tenant_id = current_tenant_id()
            )
            WITH CHECK (
                is_super_admin() OR
                user_id = current_user_id() OR
                tenant_id = current_tenant_id()
            );
    """)

    # ── Enable RLS on dasha_periods table ─────────────────────────────────────
    op.execute("ALTER TABLE dasha_periods ENABLE ROW LEVEL SECURITY;")

    # Dasha periods: access via birth chart ownership
    op.execute("""
        CREATE POLICY dasha_periods_tenant_isolation ON dasha_periods
            FOR ALL
            USING (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = dasha_periods.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            )
            WITH CHECK (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = dasha_periods.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            );
    """)

    # ── Enable RLS on transit_readings table ──────────────────────────────────
    op.execute("ALTER TABLE transit_readings ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY transit_readings_tenant_isolation ON transit_readings
            FOR ALL
            USING (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = transit_readings.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            )
            WITH CHECK (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = transit_readings.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            );
    """)

    # ── Enable RLS on yoga_readings table ─────────────────────────────────────
    op.execute("ALTER TABLE yoga_readings ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY yoga_readings_tenant_isolation ON yoga_readings
            FOR ALL
            USING (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = yoga_readings.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            )
            WITH CHECK (
                is_super_admin() OR
                EXISTS (
                    SELECT 1 FROM birth_charts bc
                    WHERE bc.id = yoga_readings.chart_id
                    AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id())
                )
            );
    """)

    # ── Enable RLS on notifications table ─────────────────────────────────────
    op.execute("ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY notifications_tenant_isolation ON notifications
            FOR ALL
            USING (
                is_super_admin() OR
                user_id = current_user_id()
            )
            WITH CHECK (
                is_super_admin() OR
                user_id = current_user_id()
            );
    """)

    # ── Enable RLS on audit_log table ─────────────────────────────────────────
    op.execute("ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY audit_log_tenant_isolation ON audit_log
            FOR ALL
            USING (
                is_super_admin() OR
                tenant_id = current_tenant_id()
            )
            WITH CHECK (
                is_super_admin() OR
                tenant_id = current_tenant_id()
            );
    """)

    # ── Enable RLS on platform_settings table ─────────────────────────────────
    op.execute("ALTER TABLE platform_settings ENABLE ROW LEVEL SECURITY;")

    # Platform settings: admin and super_admin can read, only super_admin can modify
    op.execute("""
        CREATE POLICY platform_settings_read ON platform_settings
            FOR SELECT
            USING (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            );
    """)

    op.execute("""
        CREATE POLICY platform_settings_write ON platform_settings
            FOR ALL
            USING (is_super_admin())
            WITH CHECK (is_super_admin());
    """)

    # ── Enable RLS on roles table ─────────────────────────────────────────────
    op.execute("ALTER TABLE roles ENABLE ROW LEVEL SECURITY;")

    # Roles: super_admin manages all, tenant admins manage their tenant roles
    op.execute("""
        CREATE POLICY roles_tenant_isolation ON roles
            FOR ALL
            USING (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            )
            WITH CHECK (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            );
    """)

    # ── Enable RLS on permissions table ───────────────────────────────────────
    op.execute("ALTER TABLE permissions ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY permissions_tenant_isolation ON permissions
            FOR ALL
            USING (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            )
            WITH CHECK (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            );
    """)

    # ── Enable RLS on role_permissions table ──────────────────────────────────
    op.execute("ALTER TABLE role_permissions ENABLE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY role_permissions_tenant_isolation ON role_permissions
            FOR ALL
            USING (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            )
            WITH CHECK (
                is_super_admin() OR
                current_setting('app.current_user_role', true) IN ('admin', 'super_admin')
            );
    """)


def downgrade():
    # Drop all policies
    tables = [
        'users', 'tenants', 'refresh_tokens', 'birth_charts',
        'dasha_periods', 'transit_readings', 'yoga_readings',
        'notifications', 'audit_log', 'platform_settings',
        'roles', 'permissions', 'role_permissions'
    ]

    for table in tables:
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    # Drop helper functions
    op.execute("DROP FUNCTION IF EXISTS current_tenant_id();")
    op.execute("DROP FUNCTION IF EXISTS current_user_id();")
    op.execute("DROP FUNCTION IF EXISTS is_super_admin();")