from datetime import datetime

from pydantic import BaseModel


class DatasetIssue(BaseModel):
    row_number: int | None
    column_name: str | None
    severity: str
    error_code: str
    message: str


class DatasetSummary(BaseModel):
    total_rows: int
    valid_rows: int
    invalid_rows: int
    warning_count: int


class DatasetPreviewRow(BaseModel):
    supplier_id: str
    supplier_name: str
    country: str
    region: str | None
    industry: str | None
    year: int
    financial_score: float
    delivery_score: float
    quality_score: float
    regulatory_score: float
    sustainability_score: float
    erp_transactions: int
    incidents_count: int


class DatasetValidationResponse(BaseModel):
    dataset_id: str
    filename: str
    status: str
    summary: DatasetSummary
    issues: list[DatasetIssue]
    preview: list[DatasetPreviewRow]


class DatasetHistoryItem(BaseModel):
    dataset_id: str
    filename: str
    status: str
    summary: DatasetSummary
    uploaded_at: datetime | None
    analyzed_at: datetime | None


class DatasetHistoryResponse(BaseModel):
    items: list[DatasetHistoryItem]
    total: int
    limit: int
    offset: int


class DatasetAnalysisResponse(BaseModel):
    dataset_id: str
    status: str
    imported_suppliers: int
    imported_scores: int
    created_suppliers: int = 0
    updated_suppliers: int = 0
    created_scores: int = 0
    updated_scores: int = 0
    formula_version: str


class DatasetReviewSupplier(BaseModel):
    supplier_id: str
    supplier_name: str
    year: int
    action: str


class DatasetReviewResponse(BaseModel):
    dataset_id: str
    status: str
    can_analyze: bool
    total_valid_rows: int
    created_suppliers: int
    updated_suppliers: int
    created_scores: int
    updated_scores: int
    sample: list[DatasetReviewSupplier]
