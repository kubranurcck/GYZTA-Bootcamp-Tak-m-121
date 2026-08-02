from pydantic import BaseModel


class TopRiskSupplier(BaseModel):
    supplier_code: str
    name: str
    country: str
    mcdm_score: float
    risk_category: str
    incidents_count: int


class DashboardSummary(BaseModel):
    year: int | None
    total_suppliers: int
    high_risk_suppliers: int
    average_mcdm_score: float
    total_incidents: int
    risk_distribution: dict[str, int]
    dimension_averages: dict[str, float]
    top_risk_suppliers: list[TopRiskSupplier]
