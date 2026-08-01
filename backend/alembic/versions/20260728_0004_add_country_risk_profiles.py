"""add country risk profiles

Revision ID: 20260728_0004
Revises: 20260728_0003
Create Date: 2026-07-28
"""
import sqlalchemy as sa

from alembic import op

revision = "20260728_0004"
down_revision = "20260728_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "country_risk_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("country_id", sa.Integer(), nullable=False),
        sa.Column("political_score", sa.Float(), nullable=False),
        sa.Column("economic_score", sa.Float(), nullable=False),
        sa.Column("logistics_score", sa.Float(), nullable=False),
        sa.Column("natural_disaster_score", sa.Float(), nullable=False),
        sa.Column("trade_score", sa.Float(), nullable=False),
        sa.Column("currency_score", sa.Float(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("trend", sa.String(length=20), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("political_score >= 0 AND political_score <= 100", name="ck_country_risk_political_range"),
        sa.CheckConstraint("economic_score >= 0 AND economic_score <= 100", name="ck_country_risk_economic_range"),
        sa.CheckConstraint("logistics_score >= 0 AND logistics_score <= 100", name="ck_country_risk_logistics_range"),
        sa.CheckConstraint("natural_disaster_score >= 0 AND natural_disaster_score <= 100", name="ck_country_risk_natural_range"),
        sa.CheckConstraint("trade_score >= 0 AND trade_score <= 100", name="ck_country_risk_trade_range"),
        sa.CheckConstraint("currency_score >= 0 AND currency_score <= 100", name="ck_country_risk_currency_range"),
        sa.CheckConstraint("category IN ('Low', 'Medium', 'High', 'Critical')", name="ck_country_risk_category"),
        sa.CheckConstraint("trend IN ('Improving', 'Stable', 'Worsening')", name="ck_country_risk_trend"),
        sa.ForeignKeyConstraint(["country_id"], ["countries.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("country_id"),
    )
    op.create_index(op.f("ix_country_risk_profiles_country_id"), "country_risk_profiles", ["country_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_country_risk_profiles_country_id"), table_name="country_risk_profiles")
    op.drop_table("country_risk_profiles")
