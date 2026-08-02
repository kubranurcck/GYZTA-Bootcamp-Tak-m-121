from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class SupplierYearlyScore(Base):
    __tablename__ = "supplier_yearly_scores"
    __table_args__ = (
        UniqueConstraint("supplier_id", "year", name="uq_supplier_year"),
        CheckConstraint("financial_score >= 0 AND financial_score <= 100", name="ck_financial_score_range"),
        CheckConstraint("delivery_score >= 0 AND delivery_score <= 100", name="ck_delivery_score_range"),
        CheckConstraint("quality_score >= 0 AND quality_score <= 100", name="ck_quality_score_range"),
        CheckConstraint("regulatory_score >= 0 AND regulatory_score <= 100", name="ck_regulatory_score_range"),
        CheckConstraint("sustainability_score >= 0 AND sustainability_score <= 100", name="ck_sustainability_score_range"),
        CheckConstraint("incidents_count >= 0", name="ck_incidents_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"), nullable=False, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    financial_score: Mapped[float] = mapped_column(Float, nullable=False)
    delivery_score: Mapped[float] = mapped_column(Float, nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, nullable=False)
    regulatory_score: Mapped[float] = mapped_column(Float, nullable=False)
    sustainability_score: Mapped[float] = mapped_column(Float, nullable=False)
    erp_transactions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    incidents_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mcdm_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(20), nullable=False)
    formula_version: Mapped[str] = mapped_column(String(40), nullable=False)
    dataset_upload_id: Mapped[str | None] = mapped_column(ForeignKey("dataset_uploads.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    supplier = relationship("Supplier", back_populates="yearly_scores")
    dataset_upload = relationship("DatasetUpload")
