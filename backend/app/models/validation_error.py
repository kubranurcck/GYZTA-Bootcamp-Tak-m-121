from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class DatasetValidationError(Base):
    __tablename__ = "dataset_validation_errors"
    __table_args__ = (CheckConstraint("severity IN ('WARNING', 'ERROR')", name="ck_validation_error_severity"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_upload_id: Mapped[str] = mapped_column(ForeignKey("dataset_uploads.id"), nullable=False, index=True)
    row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error_code: Mapped[str] = mapped_column(String(80), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    dataset_upload = relationship("DatasetUpload", back_populates="validation_errors")
