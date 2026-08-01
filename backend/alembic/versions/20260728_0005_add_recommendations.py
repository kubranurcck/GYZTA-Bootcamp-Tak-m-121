"""add supplier recommendations

Revision ID: 20260728_0005
Revises: 20260728_0004
Create Date: 2026-07-28
"""
import sqlalchemy as sa

from alembic import op

revision = "20260728_0005"
down_revision = "20260728_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "supplier_recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("recommendation_type", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("severity IN ('LOW', 'MEDIUM', 'HIGH')", name="ck_recommendation_severity"),
        sa.CheckConstraint("status IN ('OPEN', 'ACCEPTED', 'DISMISSED')", name="ck_recommendation_status"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("supplier_id", "year", "recommendation_type", name="uq_supplier_recommendation_type_year"),
    )
    op.create_index(op.f("ix_supplier_recommendations_supplier_id"), "supplier_recommendations", ["supplier_id"], unique=False)
    op.create_index(op.f("ix_supplier_recommendations_year"), "supplier_recommendations", ["year"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_supplier_recommendations_year"), table_name="supplier_recommendations")
    op.drop_index(op.f("ix_supplier_recommendations_supplier_id"), table_name="supplier_recommendations")
    op.drop_table("supplier_recommendations")
