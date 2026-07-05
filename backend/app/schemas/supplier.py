from datetime import date
from typing import Literal

from pydantic import BaseModel

SupplierWorkflowStatus = Literal["ACTIVE", "UNDER_REVIEW", "SUSPENDED", "APPROVED"]


class CountryOut(BaseModel):
    name: str
    iso_code: str | None = None
    region: str | None = None


class SupplierScoreOut(BaseModel):
    year: int
    financial_score: float
    delivery_score: float
    quality_score: float
    regulatory_score: float
    sustainability_score: float
    erp_transactions: int
    incidents_count: int
    mcdm_score: float
    risk_category: str
    formula_version: str


class SupplierWorkflowOut(BaseModel):
    status: SupplierWorkflowStatus
    watchlist: bool
    owner: str | None
    review_due_date: date | None
    notes: str | None


class SupplierWorkflowUpdate(BaseModel):
    status: SupplierWorkflowStatus | None = None
    watchlist: bool | None = None
    owner: str | None = None
    review_due_date: date | None = None
    notes: str | None = None


class SupplierListItem(BaseModel):
    supplier_code: str
    name: str
    country: CountryOut
    region: str | None
    industry: str | None
    score: SupplierScoreOut
    workflow: SupplierWorkflowOut


class SupplierListResponse(BaseModel):
    items: list[SupplierListItem]
    total: int
    limit: int
    offset: int


class SupplierDetail(BaseModel):
    supplier_code: str
    name: str
    country: CountryOut
    region: str | None
    industry: str | None
    selected_year: SupplierScoreOut
    history: list[SupplierScoreOut]
    workflow: SupplierWorkflowOut
