from datetime import datetime
from typing import Literal

from pydantic import BaseModel

RecommendationSeverity = Literal["LOW", "MEDIUM", "HIGH"]
RecommendationStatus = Literal["OPEN", "ACCEPTED", "DISMISSED"]


class RecommendationOut(BaseModel):
    id: int
    supplier_code: str
    supplier_name: str
    year: int
    recommendation_type: str
    title: str
    message: str
    severity: RecommendationSeverity
    status: RecommendationStatus
    created_at: datetime | None
    updated_at: datetime | None


class RecommendationListResponse(BaseModel):
    items: list[RecommendationOut]
    total: int


class RecommendationUpdate(BaseModel):
    status: RecommendationStatus
