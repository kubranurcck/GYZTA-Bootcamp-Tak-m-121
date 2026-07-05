from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.dataset import DatasetAnalysisResponse, DatasetHistoryResponse, DatasetReviewResponse, DatasetValidationResponse
from app.services.dataset_service import analyze_dataset, delete_dataset, get_dataset_report, list_dataset_history, review_dataset_import, upload_and_validate_dataset

router = APIRouter()


@router.get("", response_model=DatasetHistoryResponse)
def dataset_history(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> DatasetHistoryResponse:
    return list_dataset_history(db, limit=limit, offset=offset)


@router.post("", response_model=DatasetValidationResponse, status_code=201)
def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> DatasetValidationResponse:
    return upload_and_validate_dataset(db, file)


@router.get("/{dataset_id}", response_model=DatasetValidationResponse)
def dataset_detail(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> DatasetValidationResponse:
    return get_dataset_report(db, dataset_id)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset_endpoint(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> Response:
    delete_dataset(db, dataset_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{dataset_id}/review", response_model=DatasetReviewResponse)
def dataset_import_review(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> DatasetReviewResponse:
    return review_dataset_import(db, dataset_id)


@router.post("/{dataset_id}/analyze", response_model=DatasetAnalysisResponse)
def analyze_dataset_endpoint(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> DatasetAnalysisResponse:
    return analyze_dataset(db, dataset_id)
