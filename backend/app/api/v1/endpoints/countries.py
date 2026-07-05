from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.country_risk import CountryRiskListResponse, CountryRiskOut, CountryRiskUpdate
from app.services.country_risk_service import get_country_risk, list_country_risks, update_country_risk

router = APIRouter()


@router.get("/risk", response_model=CountryRiskListResponse)
def country_risk_list(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> CountryRiskListResponse:
    return list_country_risks(db)


@router.get("/{country_name}/risk", response_model=CountryRiskOut)
def country_risk_detail(
    country_name: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> CountryRiskOut:
    return get_country_risk(db, country_name)


@router.patch("/{country_name}/risk", response_model=CountryRiskOut)
def country_risk_update(
    country_name: str,
    payload: CountryRiskUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "analyst")),
) -> CountryRiskOut:
    return update_country_risk(db, country_name, payload)
