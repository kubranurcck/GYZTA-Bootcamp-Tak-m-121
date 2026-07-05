from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.supplier import SupplierDetail, SupplierListResponse, SupplierWorkflowOut, SupplierWorkflowUpdate
from app.services.supplier_service import get_supplier_detail, list_suppliers, update_supplier_workflow

router = APIRouter()


@router.get("", response_model=SupplierListResponse)
def suppliers(
    year: int | None = Query(default=None, ge=2000, le=2100),
    search: str | None = None,
    risk_category: str | None = Query(default=None, pattern="^(Low|Medium|High)$"),
    country: str | None = None,
    sort_by: str = Query(default="mcdm_score"),
    sort_direction: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SupplierListResponse:
    return list_suppliers(db, year, search, risk_category, country, sort_by, sort_direction, limit, offset)


@router.get("/{supplier_code}", response_model=SupplierDetail)
def supplier_detail(
    supplier_code: str,
    year: int | None = Query(default=None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> SupplierDetail:
    return get_supplier_detail(db, supplier_code, year)


@router.patch("/{supplier_code}/workflow", response_model=SupplierWorkflowOut)
def supplier_workflow_update(
    supplier_code: str,
    payload: SupplierWorkflowUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> SupplierWorkflowOut:
    return update_supplier_workflow(db, supplier_code, payload)
