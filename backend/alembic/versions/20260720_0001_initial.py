"""initial phase 1 tables

Revision ID: 20260720_0001
Revises:
Create Date: 2026-07-20
"""
import sqlalchemy as sa

from alembic import op

revision = "20260720_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "countries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("iso_code", sa.String(length=3), nullable=True),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index(op.f("ix_countries_name"), "countries", ["name"], unique=False)
    op.create_table(
        "dataset_uploads",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("valid_rows", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("warning_count", sa.Integer(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('UPLOADED', 'VALIDATED', 'VALIDATION_FAILED', 'ANALYZING', 'COMPLETED', 'FAILED')", name="ck_dataset_upload_status"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplier_code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("country_id", sa.Integer(), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=True),
        sa.Column("industry", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["country_id"], ["countries.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("supplier_code"),
    )
    op.create_index(op.f("ix_suppliers_supplier_code"), "suppliers", ["supplier_code"], unique=False)
    op.create_table(
        "dataset_validation_errors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dataset_upload_id", sa.String(length=36), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=True),
        sa.Column("column_name", sa.String(length=120), nullable=True),
        sa.Column("error_code", sa.String(length=80), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("severity IN ('WARNING', 'ERROR')", name="ck_validation_error_severity"),
        sa.ForeignKeyConstraint(["dataset_upload_id"], ["dataset_uploads.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_dataset_validation_errors_dataset_upload_id"), "dataset_validation_errors", ["dataset_upload_id"], unique=False)
    op.create_table(
        "supplier_yearly_scores",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("financial_score", sa.Float(), nullable=False),
        sa.Column("delivery_score", sa.Float(), nullable=False),
        sa.Column("quality_score", sa.Float(), nullable=False),
        sa.Column("regulatory_score", sa.Float(), nullable=False),
        sa.Column("sustainability_score", sa.Float(), nullable=False),
        sa.Column("erp_transactions", sa.Integer(), nullable=False),
        sa.Column("incidents_count", sa.Integer(), nullable=False),
        sa.Column("mcdm_score", sa.Float(), nullable=False),
        sa.Column("risk_category", sa.String(length=20), nullable=False),
        sa.Column("formula_version", sa.String(length=40), nullable=False),
        sa.Column("dataset_upload_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("delivery_score >= 0 AND delivery_score <= 100", name="ck_delivery_score_range"),
        sa.CheckConstraint("financial_score >= 0 AND financial_score <= 100", name="ck_financial_score_range"),
        sa.CheckConstraint("incidents_count >= 0", name="ck_incidents_nonnegative"),
        sa.CheckConstraint("quality_score >= 0 AND quality_score <= 100", name="ck_quality_score_range"),
        sa.CheckConstraint("regulatory_score >= 0 AND regulatory_score <= 100", name="ck_regulatory_score_range"),
        sa.CheckConstraint("sustainability_score >= 0 AND sustainability_score <= 100", name="ck_sustainability_score_range"),
        sa.ForeignKeyConstraint(["dataset_upload_id"], ["dataset_uploads.id"]),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("supplier_id", "year", name="uq_supplier_year"),
    )
    op.create_index(op.f("ix_supplier_yearly_scores_supplier_id"), "supplier_yearly_scores", ["supplier_id"], unique=False)
    op.create_index(op.f("ix_supplier_yearly_scores_year"), "supplier_yearly_scores", ["year"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_supplier_yearly_scores_year"), table_name="supplier_yearly_scores")
    op.drop_index(op.f("ix_supplier_yearly_scores_supplier_id"), table_name="supplier_yearly_scores")
    op.drop_table("supplier_yearly_scores")
    op.drop_index(op.f("ix_dataset_validation_errors_dataset_upload_id"), table_name="dataset_validation_errors")
    op.drop_table("dataset_validation_errors")
    op.drop_index(op.f("ix_suppliers_supplier_code"), table_name="suppliers")
    op.drop_table("suppliers")
    op.drop_table("dataset_uploads")
    op.drop_index(op.f("ix_countries_name"), table_name="countries")
    op.drop_table("countries")
