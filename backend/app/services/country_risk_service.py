from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import SupplierIQError
from app.models.country import Country
from app.models.country_risk import CountryRiskProfile
from app.models.supplier import Supplier
from app.models.supplier_score import SupplierYearlyScore
from app.schemas.country_risk import CountryRiskComponents, CountryRiskListResponse, CountryRiskOut, CountryRiskUpdate

COUNTRY_RISK_WEIGHTS = {
    "political_score": 0.25,
    "economic_score": 0.20,
    "logistics_score": 0.15,
    "natural_disaster_score": 0.15,
    "trade_score": 0.15,
    "currency_score": 0.10,
}

DEFAULT_COUNTRY_RISK_PROFILE = {
    "political_score": 35,
    "economic_score": 35,
    "logistics_score": 35,
    "natural_disaster_score": 35,
    "trade_score": 35,
    "currency_score": 35,
    "trend": "Stable",
}

DEMO_COUNTRY_RISK_PROFILES = {
    "Brazil": {
        "political_score": 48,
        "economic_score": 52,
        "logistics_score": 44,
        "natural_disaster_score": 38,
        "trade_score": 42,
        "currency_score": 58,
        "trend": "Stable",
    },
    "Canada": {
        "political_score": 16,
        "economic_score": 18,
        "logistics_score": 22,
        "natural_disaster_score": 28,
        "trade_score": 18,
        "currency_score": 16,
        "trend": "Stable",
    },
    "China": {
        "political_score": 68,
        "economic_score": 55,
        "logistics_score": 48,
        "natural_disaster_score": 32,
        "trade_score": 72,
        "currency_score": 45,
        "trend": "Worsening",
    },
    "Czechia": {
        "political_score": 24,
        "economic_score": 30,
        "logistics_score": 28,
        "natural_disaster_score": 18,
        "trade_score": 24,
        "currency_score": 26,
        "trend": "Stable",
    },
    "France": {
        "political_score": 26,
        "economic_score": 30,
        "logistics_score": 24,
        "natural_disaster_score": 22,
        "trade_score": 24,
        "currency_score": 22,
        "trend": "Stable",
    },
    "Germany": {
        "political_score": 18,
        "economic_score": 24,
        "logistics_score": 20,
        "natural_disaster_score": 18,
        "trade_score": 22,
        "currency_score": 18,
        "trend": "Stable",
    },
    "India": {
        "political_score": 46,
        "economic_score": 42,
        "logistics_score": 50,
        "natural_disaster_score": 44,
        "trade_score": 38,
        "currency_score": 40,
        "trend": "Improving",
    },
    "Italy": {
        "political_score": 34,
        "economic_score": 38,
        "logistics_score": 30,
        "natural_disaster_score": 34,
        "trade_score": 28,
        "currency_score": 26,
        "trend": "Stable",
    },
    "Japan": {
        "political_score": 18,
        "economic_score": 22,
        "logistics_score": 18,
        "natural_disaster_score": 52,
        "trade_score": 20,
        "currency_score": 24,
        "trend": "Stable",
    },
    "Mexico": {
        "political_score": 52,
        "economic_score": 44,
        "logistics_score": 42,
        "natural_disaster_score": 36,
        "trade_score": 40,
        "currency_score": 46,
        "trend": "Stable",
    },
    "Netherlands": {
        "political_score": 18,
        "economic_score": 22,
        "logistics_score": 16,
        "natural_disaster_score": 20,
        "trade_score": 18,
        "currency_score": 16,
        "trend": "Stable",
    },
    "Poland": {
        "political_score": 30,
        "economic_score": 32,
        "logistics_score": 26,
        "natural_disaster_score": 18,
        "trade_score": 28,
        "currency_score": 30,
        "trend": "Stable",
    },
    "South Africa": {
        "political_score": 62,
        "economic_score": 64,
        "logistics_score": 56,
        "natural_disaster_score": 40,
        "trade_score": 44,
        "currency_score": 62,
        "trend": "Worsening",
    },
    "South Korea": {
        "political_score": 42,
        "economic_score": 28,
        "logistics_score": 22,
        "natural_disaster_score": 24,
        "trade_score": 34,
        "currency_score": 26,
        "trend": "Stable",
    },
    "Spain": {
        "political_score": 28,
        "economic_score": 34,
        "logistics_score": 26,
        "natural_disaster_score": 32,
        "trade_score": 24,
        "currency_score": 24,
        "trend": "Stable",
    },
    "Taiwan": {
        "political_score": 72,
        "economic_score": 34,
        "logistics_score": 36,
        "natural_disaster_score": 46,
        "trade_score": 58,
        "currency_score": 28,
        "trend": "Worsening",
    },
    "Turkey": {
        "political_score": 46,
        "economic_score": 54,
        "logistics_score": 34,
        "natural_disaster_score": 42,
        "trade_score": 36,
        "currency_score": 58,
        "trend": "Stable",
    },
    "United States": {
        "political_score": 28,
        "economic_score": 22,
        "logistics_score": 18,
        "natural_disaster_score": 34,
        "trade_score": 26,
        "currency_score": 18,
        "trend": "Stable",
    },
}


def calculate_country_risk_category(score: float) -> str:
    if score >= 75:
        return "Critical"
    if score >= 55:
        return "High"
    if score >= 35:
        return "Medium"
    return "Low"


def calculate_country_risk_score(profile: CountryRiskProfile) -> float:
    score = sum(getattr(profile, field) * weight for field, weight in COUNTRY_RISK_WEIGHTS.items())
    return round(score, 2)


def _default_profile(country: Country) -> CountryRiskProfile:
    baseline = {**DEFAULT_COUNTRY_RISK_PROFILE, **DEMO_COUNTRY_RISK_PROFILES.get(country.name, {})}
    profile = CountryRiskProfile(
        country=country,
        political_score=baseline["political_score"],
        economic_score=baseline["economic_score"],
        logistics_score=baseline["logistics_score"],
        natural_disaster_score=baseline["natural_disaster_score"],
        trade_score=baseline["trade_score"],
        currency_score=baseline["currency_score"],
        overall_score=0,
        category="Low",
        trend=baseline["trend"],
    )
    profile.overall_score = calculate_country_risk_score(profile)
    profile.category = calculate_country_risk_category(profile.overall_score)
    return profile


def _supplier_stats(db: Session, country: Country) -> tuple[int, float | None]:
    supplier_ids = select(Supplier.id).where(Supplier.country_id == country.id)
    supplier_count = db.scalar(select(func.count()).select_from(Supplier).where(Supplier.country_id == country.id)) or 0
    avg_score = db.scalar(select(func.avg(SupplierYearlyScore.mcdm_score)).where(SupplierYearlyScore.supplier_id.in_(supplier_ids)))
    return supplier_count, round(float(avg_score), 1) if avg_score is not None else None


def _to_out(db: Session, country: Country) -> CountryRiskOut:
    profile = country.risk_profile or _default_profile(country)
    supplier_count, average_supplier_score = _supplier_stats(db, country)
    return CountryRiskOut(
        country=country.name,
        iso_code=country.iso_code,
        region=country.region,
        overall_score=profile.overall_score,
        category=profile.category,  # type: ignore[arg-type]
        trend=profile.trend,  # type: ignore[arg-type]
        components=CountryRiskComponents(
            political=profile.political_score,
            economic=profile.economic_score,
            logistics=profile.logistics_score,
            natural_disaster=profile.natural_disaster_score,
            trade=profile.trade_score,
            currency=profile.currency_score,
        ),
        supplier_count=supplier_count,
        average_supplier_score=average_supplier_score,
    )


def list_country_risks(db: Session) -> CountryRiskListResponse:
    countries = list(db.scalars(select(Country).options(joinedload(Country.risk_profile)).order_by(Country.name)))
    items = [_to_out(db, country) for country in countries]
    items.sort(key=lambda item: item.overall_score, reverse=True)
    return CountryRiskListResponse(items=items, total=len(items))


def get_country_risk(db: Session, country_name: str) -> CountryRiskOut:
    country = db.scalar(select(Country).options(joinedload(Country.risk_profile)).where(Country.name == country_name))
    if not country:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Country not found.", 404)
    return _to_out(db, country)


def update_country_risk(db: Session, country_name: str, payload: CountryRiskUpdate) -> CountryRiskOut:
    country = db.scalar(select(Country).options(joinedload(Country.risk_profile)).where(Country.name == country_name))
    if not country:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Country not found.", 404)
    profile = country.risk_profile
    if not profile:
        profile = _default_profile(country)
        db.add(profile)
        db.flush()
    for field in payload.model_fields_set:
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)
    profile.overall_score = calculate_country_risk_score(profile)
    profile.category = calculate_country_risk_category(profile.overall_score)
    db.commit()
    db.refresh(country)
    return _to_out(db, country)
