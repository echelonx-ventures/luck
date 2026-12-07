"""Fix SettingCategory enum to match model.

Revision ID: 011
Revises: 51826078cffd
Create Date: 2026-12-07
"""

from alembic import op

revision = "011"
down_revision = "51826078cffd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Rename existing enum type
    op.execute("ALTER TYPE settingcategory RENAME TO settingcategory_old")

    # Create new enum with correct values matching model
    op.execute("""
        CREATE TYPE settingcategory AS ENUM (
            'system', 'encryption', 'api', 'smtp', 'astrology',
            'rate_limit', 'payment', 'i18n', 'auth', 'provider'
        )
    """)

    # Alter column to use new enum type
    op.execute("""
        ALTER TABLE platform_settings
        ALTER COLUMN category TYPE settingcategory
        USING category::text::settingcategory
    """)

    # Drop old enum
    op.execute("DROP TYPE settingcategory_old")


def downgrade() -> None:
    # Rename current enum
    op.execute("ALTER TYPE settingcategory RENAME TO settingcategory_new")

    # Recreate old enum
    op.execute("""
        CREATE TYPE settingcategory AS ENUM (
            'system', 'smtp', 'api', 'astrology', 'stripe', 'localization',
            'security', 'limits', 'ui', 'integrations'
        )
    """)

    # Alter column back
    op.execute("""
        ALTER TABLE platform_settings
        ALTER COLUMN category TYPE settingcategory
        USING category::text::settingcategory
    """)

    # Drop new enum
    op.execute("DROP TYPE settingcategory_new")
