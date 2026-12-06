"""enable RLS on the remaining tenant-scoped tables (marketplace, billing,
chat, reports, webhooks, consents/retention, share links).

Revision ID: 010
Revises: 009
Create Date: 2026-12-06

Tables protected here (all verified to carry a tenant_id column):
  astrologers, astrologer_embeddings, classical_texts, classical_text_embeddings,
  webhook_endpoints, chat_sessions, astrologer_bookings,
  subscriptions, invoices, payments, usage_records, report_jobs,
  user_consents, data_retention_policies, purge_logs

Child tables reached through a protected parent FK:
  astrologer_schedules, astrologer_reviews (-> astrologers),
  chat_messages (-> chat_sessions), webhook_deliveries (-> webhook_endpoints),
  share_links (-> birth_charts)

Global/reference tables (billing_plans, exchange_rates, webhook_events,
roles, permissions, platform_settings) stay readable by all authenticated
tenants and are intentionally NOT tenant-isolated.
"""

from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


# (table, condition) — condition is the USING/WITH CHECK body.
# $t$ = tenant-isolated row, $u$ = owned by current user, $s$ = super admin,
# $p$ = parent row visible under its own policy.
TABLES = [
    # ── direct tenant_id ────────────────────────────────────────────────
    ("astrologers", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("astrologer_embeddings", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("classical_texts", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("classical_text_embeddings", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("webhook_endpoints", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("subscriptions", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("invoices", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("payments", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("report_jobs", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("data_retention_policies", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("purge_logs", "is_super_admin() OR tenant_id = current_tenant_id()"),
    ("user_consents", "is_super_admin() OR user_id = current_user_id() OR tenant_id = current_tenant_id()"),
    # ── tenant_id + user ownership (tenant staff manage; users see own) ─
    ("chat_sessions", "is_super_admin() OR user_id = current_user_id() OR tenant_id = current_tenant_id()"),
    ("astrologer_bookings", "is_super_admin() OR user_id = current_user_id() OR tenant_id = current_tenant_id()"),
    ("usage_records", "is_super_admin() OR user_id = current_user_id() OR tenant_id = current_tenant_id()"),
    # ── child tables via protected parent FK ────────────────────────────
    (
        "astrologer_schedules",
        "is_super_admin() OR EXISTS (SELECT 1 FROM astrologers a WHERE a.id = astrologer_schedules.astrologer_id AND (a.tenant_id = current_tenant_id()))",
    ),
    (
        "astrologer_reviews",
        "is_super_admin() OR user_id = current_user_id() OR EXISTS (SELECT 1 FROM astrologers a WHERE a.id = astrologer_reviews.astrologer_id AND a.tenant_id = current_tenant_id())",
    ),
    (
        "chat_messages",
        "is_super_admin() OR EXISTS (SELECT 1 FROM chat_sessions cs WHERE cs.id = chat_messages.session_id AND (cs.user_id = current_user_id() OR cs.tenant_id = current_tenant_id()))",
    ),
    (
        "webhook_deliveries",
        "is_super_admin() OR EXISTS (SELECT 1 FROM webhook_endpoints we WHERE we.id = webhook_deliveries.endpoint_id AND we.tenant_id = current_tenant_id())",
    ),
    (
        "share_links",
        "is_super_admin() OR EXISTS (SELECT 1 FROM birth_charts bc WHERE bc.id::text = share_links.chart_id AND (bc.user_id = current_user_id() OR bc.tenant_id = current_tenant_id()))",
    ),
]


def upgrade():
    for table, cond in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"""
            CREATE POLICY {table}_tenant_isolation ON {table}
                FOR ALL
                USING ({cond})
                WITH CHECK ({cond});
        """)


def downgrade():
    for table, _ in TABLES:
        op.execute(f"DROP POLICY IF EXISTS {table}_tenant_isolation ON {table};")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")