"""add supplier risk workflows

Revision ID: 20260728_0003
Revises: 20260725_0002
Create Date: 2026-07-28
"""
import sqlalchemy as sa

from alembic import op

revision = "20260728_0003"
down_revision = "20260725_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "supplier_risk_workflows",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("watchlist", sa.Boolean(), nullable=False),
        sa.Column("owner", sa.String(length=255), nullable=True),
        sa.Column("review_due_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status IN ('ACTIVE', 'UNDER_REVIEW', 'SUSPENDED', 'APPROVED')", name="ck_supplier_workflow_status"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("supplier_id"),
    )
    op.create_index(op.f("ix_supplier_risk_workflows_supplier_id"), "supplier_risk_workflows", ["supplier_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_supplier_risk_workflows_supplier_id"), table_name="supplier_risk_workflows")
    op.drop_table("supplier_risk_workflows")
