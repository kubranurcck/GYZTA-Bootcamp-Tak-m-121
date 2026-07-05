import pytest

from app.core.exceptions import SupplierIQError
from app.services.scoring_service import calculate_mcdm_score, calculate_score_and_category, categorize_risk


def test_all_scores_100() -> None:
    assert calculate_mcdm_score(financial_score=100, delivery_score=100, quality_score=100, regulatory_score=100, sustainability_score=100) == 100


def test_all_scores_0() -> None:
    assert calculate_mcdm_score(financial_score=0, delivery_score=0, quality_score=0, regulatory_score=0, sustainability_score=0) == 0


def test_thresholds() -> None:
    assert categorize_risk(75) == "Low"
    assert categorize_risk(55) == "Medium"
    assert categorize_risk(54.99) == "High"


def test_weighted_formula_correctness() -> None:
    score, category = calculate_score_and_category(financial_score=80, delivery_score=70, quality_score=60, regulatory_score=50, sustainability_score=40)
    assert score == 62.10
    assert category == "Medium"


def test_rounding_behavior() -> None:
    assert calculate_mcdm_score(financial_score=55.555, delivery_score=55.555, quality_score=55.555, regulatory_score=55.555, sustainability_score=55.555) == 55.56


def test_invalid_values_rejected() -> None:
    with pytest.raises(SupplierIQError):
        calculate_mcdm_score(financial_score=101, delivery_score=80, quality_score=80, regulatory_score=80, sustainability_score=80)
