
"""create birth_charts, dasha_periods, transit_readings, yoga_readings.

Revision ID: 003
Revises: 002
Create Date: 2024-01-15
"""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade():
    # ── Birth Charts ──────────────────────────────────────────────────────────
    op.create_table(
        "birth_charts",
        sa.Column("id", sa.String(36), primary_key=True,
                  default=lambda: str(uuid.uuid4())),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("tenant_id", sa.Integer(),
                  sa.ForeignKey("tenants.id", ondelete="CASCADE"),
                  nullable=True, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        # birth data
        sa.Column("birth_year", sa.Integer(), nullable=False),
        sa.Column("birth_month", sa.Integer(), nullable=False),
        sa.Column("birth_day", sa.Integer(), nullable=False),
        sa.Column("birth_hour", sa.Float(), nullable=False,
                  server_default="0"),
        sa.Column("birth_minute", sa.Float(), nullable=False,
                  server_default="0"),
        sa.Column("birth_second", sa.Float(), nullable=False,
                  server_default="0"),
        sa.Column("birth_latitude", sa.Float(), nullable=False),
        sa.Column("birth_longitude", sa.Float(), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False,
                  server_default="Asia/Kolkata"),
        # calculation parameters
        sa.Column("ayanamsa", sa.String(50), nullable=False,
                  server_default="lahiri"),
        sa.Column("house_system", sa.String(50), nullable=False,
                  server_default="placidus"),
        # results
        sa.Column("calculated_data", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False,
                  server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_birth_charts_user_id", "birth_charts", ["user_id"])

    # ── Dasha Periods ─────────────────────────────────────────────────────────
    op.create_table(
        "dasha_periods",
        sa.Column("id", sa.String(36), primary_key=True,
                  default=lambda: str(uuid.uuid4())),
        sa.Column("chart_id", sa.String(36),
                  sa.ForeignKey("birth_charts.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("dasha_type", sa.String(50), nullable=False,
                  server_default="vimsopaka"),
        sa.Column("mahadasha_planet", sa.String(30), nullable=False),
        sa.Column("antardasha_planet", sa.String(30), nullable=True),
        sa.Column("pratyantardasha", sa.String(30), nullable=True),
        sa.Column("start_date", sa.DateTime(), nullable=False),
        sa.Column("end_date", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dasha_periods_chart_id", "dasha_periods",
                    ["chart_id"])

    # ── Transit Readings ──────────────────────────────────────────────────────
    op.create_table(
        "transit_readings",
        sa.Column("id", sa.String(36), primary_key=True,
                  default=lambda: str(uuid.uuid4())),
        sa.Column("chart_id", sa.String(36),
                  sa.ForeignKey("birth_charts.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("transit_date", sa.DateTime(), nullable=False),
        sa.Column("transit_type", sa.String(50), nullable=False,
                  server_default="solar_return"),
        sa.Column("transiting_planet", sa.String(30), nullable=False),
        sa.Column("transiting_sign", sa.String(30), nullable=False),
        sa.Column("transiting_longitude", sa.Integer(), nullable=False),
        sa.Column("affected_house", sa.Integer(), nullable=True),
        sa.Column("affected_planet", sa.String(30), nullable=True),
        sa.Column("aspect_type", sa.String(30), nullable=True),
        sa.Column("interpretation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transit_readings_chart_id", "transit_readings",
                    ["chart_id"])

    # ── Yoga Readings ─────────────────────────────────────────────────────────
    op.create_table(
        "yoga_readings",
        sa.Column("id", sa.String(36), primary_key=True,
                  default=lambda: str(uuid.uuid4())),
        sa.Column("chart_id", sa.String(36),
                  sa.ForeignKey("birth_charts.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("yoga_name", sa.String(80), nullable=False),
        sa.Column("yoga_type", sa.String(50), nullable=False,
                  server_default="raj_yoga"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("involved_planets", sa.Text(), nullable=True),
        sa.Column("involved_houses", sa.Text(), nullable=True),
        sa.Column("strength", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Integer(), default=1),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_yoga_readings_chart_id", "yoga_readings",
                    ["chart_id"])


def downgrade():
    op.drop_table("yoga_readings")
    op.drop_table("transit_readings")
    op.drop_table("dasha_periods")
    op.drop_table("birth_charts")
