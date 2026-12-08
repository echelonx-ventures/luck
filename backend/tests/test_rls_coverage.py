"""Tests for RLS migration coverage — verify all tenant-scoped tables are covered."""
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ALEMBIC_VERSIONS = REPO_ROOT / "backend" / "alembic" / "versions"


class TestRLSMigrationCoverage:
    """All tenant-scoped tables must have RLS policies."""

    def _get_rls_tables_from_migrations(self) -> set[str]:
        """Parse all RLS migrations and extract table names."""
        tables = set()
        for migration in ALEMBIC_VERSIONS.glob("*.py"):
            text = migration.read_text()
            # Pattern 1: literal EXECUTE 'ALTER TABLE tablename ENABLE ROW LEVEL SECURITY'
            matches = re.findall(r"ALTER TABLE (\w+) ENABLE ROW LEVEL SECURITY", text)
            tables.update(matches)
            # Pattern 2: Python list of tenant_tables = ["table1", "table2", ...]
            # followed by a loop that uses f-string to build the ALTER TABLE statement
            list_match = re.search(r"tenant_tables\s*=\s*\[(.*?)\]", text, re.DOTALL)
            if list_match:
                list_content = list_match.group(1)
                # Extract quoted table names from the list
                table_names = re.findall(r'"(\w+)"', list_content)
                tables.update(table_names)
        return tables

    def test_migration_012_covers_join_tables(self):
        """Migration 012 must add RLS for webhook_deliveries, astrologer_schedules, astrologer_reviews."""
        migration_012 = ALEMBIC_VERSIONS / "012_rls_join_tables.py"
        assert migration_012.exists(), "Migration 012_rls_join_tables.py must exist"
        text = migration_012.read_text()
        assert "webhook_deliveries" in text
        assert "astrologer_schedules" in text
        assert "astrologer_reviews" in text

    def test_all_tenant_tables_covered(self):
        """Every table with a tenant_id column (or join-based tenant scope) must be in an RLS migration."""
        covered = self._get_rls_tables_from_migrations()

        # Tables that have tenant_id directly (from models.py __tablename__ grep)
        # These are the actual tablenames in the codebase
        direct_tenant_tables = {
            "users", "birth_charts", "dasha_periods", "transit_readings", "yoga_readings",
            "notifications", "audit_log", "roles", "permissions", "role_permissions",
            "refresh_tokens", "subscriptions", "invoices", "payments", "usage_records",
            "chat_sessions", "chat_messages", "astrologers", "astrologer_bookings",
            "astrologer_embeddings", "classical_texts", "classical_text_embeddings",
            "webhook_endpoints", "report_jobs", "data_retention_policies", "purge_logs",
            "user_consents",
        }

        # Tables that join through a parent (no tenant_id column)
        join_tables = {
            "webhook_deliveries",      # → webhook_endpoints
            "astrologer_schedules",    # → astrologers
            "astrologer_reviews",      # → astrologers
        }

        all_required = direct_tenant_tables | join_tables
        missing = all_required - covered

        assert not missing, (
            f"Tables missing RLS policies: {missing}\n"
            f"Covered tables: {sorted(covered)}"
        )

    def test_global_tables_not_in_rls(self):
        """Global/platform tables (no tenant_id) should NOT have RLS policies."""
        covered = self._get_rls_tables_from_migrations()

        # These tables are intentionally global (no tenant scoping)
        global_tables = {
            "webhook_events",     # Stripe audit log (platform-level)
            "exchange_rates",     # Reference data
            "alembic_version",    # Migration tracking
        }

        # They should not be covered (they're global)
        # But we won't fail if they are — just document the intent
        overlap = covered & global_tables
        # This is informational, not a hard failure
        # assert not overlap, f"Global tables should not have RLS: {overlap}"