from typing import Literal

from pydantic import BaseModel, Field

CountryRiskCategory = Literal["Low", "Medium", "High", "Critical"]
CountryRiskTrend = Literal["Improving", "Stable", "Worsening"]


class CountryRiskComponents(BaseModel):
    political: float
    economic: float
    logistics: float
    natural_disaster: float
    trade: float
    currency: float


class CountryRiskOut(BaseModel):
    country: str
    iso_code: str | None
    region: str | None
    overall_score: float
    category: CountryRiskCategory
    trend: CountryRiskTrend
    components: CountryRiskComponents
    supplier_count: int
    average_supplier_score: float | None


class CountryRiskListResponse(BaseModel):
    items: list[CountryRiskOut]
    total: int


class CountryRiskUpdate(BaseModel):
    political_score: float | None = Field(default=None, ge=0, le=100)
    economic_score: float | None = Field(default=None, ge=0, le=100)
    logistics_score: float | None = Field(default=None, ge=0, le=100)
    natural_disaster_score: float | None = Field(default=None, ge=0, le=100)
    trade_score: float | None = Field(default=None, ge=0, le=100)
    currency_score: float | None = Field(default=None, ge=0, le=100)
    trend: CountryRiskTrend | None = None
