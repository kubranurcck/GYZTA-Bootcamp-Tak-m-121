from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.recommendation import RecommendationListResponse, RecommendationOut, RecommendationUpdate
from app.services.recommendation_service import generate_supplier_recommendations, list_recommendations, update_recommendation

router = APIRouter()


@router.get("", response_model=RecommendationListResponse)
def recommendations(
    supplier_code: str | None = None,
    year: int | None = Query(default=None, ge=2000, le=2100),
    status_filter: str | None = Query(default=None, pattern="^(OPEN|ACCEPTED|DISMISSED)$"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> RecommendationListResponse:
    return list_recommendations(db, supplier_code=supplier_code, year=year, status_filter=status_filter)


@router.post("/suppliers/{supplier_code}/generate", response_model=RecommendationListResponse)
def generate_recommendations(
    supplier_code: str,
    year: int | None = Query(default=None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> RecommendationListResponse:
    return generate_supplier_recommendations(db, supplier_code, year)


@router.patch("/{recommendation_id}", response_model=RecommendationOut)
def update_recommendation_endpoint(
    recommendation_id: int,
    payload: RecommendationUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> RecommendationOut:
    return update_recommendation(db, recommendation_id, payload)
