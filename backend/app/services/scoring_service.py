from decimal import Decimal, ROUND_HALF_UP

from app.core.exceptions import SupplierIQError

MCDM_WEIGHTS = {
    "financial": 0.22,
    "delivery": 0.24,
    "quality": 0.22,
    "regulatory": 0.17,
    "sustainability": 0.15,
}
FORMULA_VERSION = "MCDM_V1"


def validate_dimension_score(value: float, field_name: str) -> float:
    if not isinstance(value, int | float):
        raise SupplierIQError("INVALID_SCORE", f"{field_name} must be numeric.")
    numeric = float(value)
    if numeric < 0 or numeric > 100:
        raise SupplierIQError("INVALID_SCORE", f"{field_name} must be between 0 and 100.")
    return numeric


def calculate_mcdm_score(
    *,
    financial_score: float,
    delivery_score: float,
    quality_score: float,
    regulatory_score: float,
    sustainability_score: float,
) -> float:
    financial = validate_dimension_score(financial_score, "financial_score")
    delivery = validate_dimension_score(delivery_score, "delivery_score")
    quality = validate_dimension_score(quality_score, "quality_score")
    regulatory = validate_dimension_score(regulatory_score, "regulatory_score")
    sustainability = validate_dimension_score(sustainability_score, "sustainability_score")
    score = (
        financial * MCDM_WEIGHTS["financial"]
        + delivery * MCDM_WEIGHTS["delivery"]
        + quality * MCDM_WEIGHTS["quality"]
        + regulatory * MCDM_WEIGHTS["regulatory"]
        + sustainability * MCDM_WEIGHTS["sustainability"]
    )
    return float(Decimal(str(score)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def categorize_risk(score: float) -> str:
    if score >= 75:
        return "Low"
    if score >= 55:
        return "Medium"
    return "High"


def calculate_score_and_category(**scores: float) -> tuple[float, str]:
    mcdm_score = calculate_mcdm_score(**scores)
    return mcdm_score, categorize_risk(mcdm_score)
