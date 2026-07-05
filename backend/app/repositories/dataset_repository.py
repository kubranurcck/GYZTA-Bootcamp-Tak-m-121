from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.dataset_upload import DatasetUpload


def get_dataset(db: Session, dataset_id: str) -> DatasetUpload | None:
    return db.scalar(select(DatasetUpload).where(DatasetUpload.id == dataset_id))


def list_datasets(db: Session, *, limit: int, offset: int) -> tuple[list[DatasetUpload], int]:
    total = db.scalar(select(func.count()).select_from(DatasetUpload)) or 0
    datasets = list(
        db.scalars(
            select(DatasetUpload)
            .order_by(DatasetUpload.uploaded_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return datasets, total
