from __future__ import annotations

import json
import math
import shutil
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import SupplierIQError
from app.models.dataset_upload import DatasetUpload
from app.models.supplier import Supplier
from app.models.supplier_score import SupplierYearlyScore
from app.models.validation_error import DatasetValidationError
from app.repositories.dataset_repository import get_dataset, list_datasets
from app.repositories.supplier_repository import get_or_create_country, get_or_create_supplier
from app.schemas.dataset import DatasetAnalysisResponse, DatasetHistoryItem, DatasetHistoryResponse, DatasetIssue, DatasetPreviewRow, DatasetReviewResponse, DatasetReviewSupplier, DatasetSummary, DatasetValidationResponse
from app.services.scoring_service import FORMULA_VERSION, calculate_score_and_category

REQUIRED_COLUMNS = [
    "Supplier_ID",
    "Supplier_Name",
    "Country",
    "Region",
    "Industry",
    "Year",
    "Financial_Stability_Score",
    "Delivery_Performance_Score",
    "Quality_Compliance_Score",
    "Regulatory_Adherence_Score",
    "Sustainability_Score",
    "ERP_Transactions",
    "Incidents_Count",
]
SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}


@dataclass
class ValidationIssue:
    row_number: int | None
    column_name: str | None
    severity: str
    error_code: str
    message: str


@dataclass
class NormalizedRow:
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


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value)) or str(value).strip() == ""


def _read_dataframe(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() == ".xlsx":
        return pd.read_excel(path, engine="openpyxl")
    raise SupplierIQError("UNSUPPORTED_FILE_TYPE", "Only CSV and XLSX files are supported.", status.HTTP_400_BAD_REQUEST)


def _parse_number(value: Any, row_number: int, column: str, issues: list[ValidationIssue]) -> float | None:
    if _is_missing(value):
        issues.append(ValidationIssue(row_number, column, "ERROR", "VALUE_REQUIRED", f"{column} is required."))
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        issues.append(ValidationIssue(row_number, column, "ERROR", "INVALID_NUMBER", f"{column} must be numeric."))
        return None
    if numeric < 0 or numeric > 100:
        issues.append(ValidationIssue(row_number, column, "ERROR", "SCORE_OUT_OF_RANGE", f"{column} must be between 0 and 100."))
        return None
    return numeric


def _parse_int(value: Any, row_number: int, column: str, issues: list[ValidationIssue], *, min_value: int | None = None) -> int | None:
    if _is_missing(value):
        issues.append(ValidationIssue(row_number, column, "ERROR", "VALUE_REQUIRED", f"{column} is required."))
        return None
    try:
        raw_numeric = float(value)
    except (TypeError, ValueError):
        issues.append(ValidationIssue(row_number, column, "ERROR", "INVALID_INTEGER", f"{column} must be an integer."))
        return None
    if not raw_numeric.is_integer():
        issues.append(ValidationIssue(row_number, column, "ERROR", "INVALID_INTEGER", f"{column} must be an integer."))
        return None
    numeric = int(raw_numeric)
    if min_value is not None and numeric < min_value:
        issues.append(ValidationIssue(row_number, column, "ERROR", "NEGATIVE_VALUE", f"{column} must be {min_value} or greater."))
        return None
    return numeric


def validate_dataset_file(path: Path) -> tuple[list[NormalizedRow], list[ValidationIssue], int]:
    try:
        df = _read_dataframe(path)
    except pd.errors.EmptyDataError as exc:
        raise SupplierIQError("EMPTY_FILE", "The uploaded file is empty.", status.HTTP_400_BAD_REQUEST) from exc
    if df.empty:
        raise SupplierIQError("EMPTY_FILE", "The uploaded file is empty.", status.HTTP_400_BAD_REQUEST)

    df.columns = [str(column).strip() for column in df.columns]
    issues: list[ValidationIssue] = []
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing_columns:
        for column in missing_columns:
            issues.append(ValidationIssue(None, column, "ERROR", "MISSING_COLUMN", f"Missing required column: {column}."))
        return [], issues, len(df)

    raw_rows: list[tuple[int, dict[str, Any]]] = []
    valid_sustainability: list[float] = []
    for idx, row in df.iterrows():
        row_number = int(idx) + 2
        row_errors_before = len([issue for issue in issues if issue.severity == "ERROR"])
        row_dict = row.to_dict()
        sustainability = row_dict.get("Sustainability_Score")
        if not _is_missing(sustainability):
            parsed = _parse_number(sustainability, row_number, "Sustainability_Score", issues)
            if parsed is not None:
                valid_sustainability.append(parsed)
        if len([issue for issue in issues if issue.severity == "ERROR"]) == row_errors_before:
            raw_rows.append((row_number, row_dict))

    sustainability_median = float(pd.Series(valid_sustainability).median()) if valid_sustainability else None
    normalized_by_key: dict[tuple[str, int], NormalizedRow] = {}
    seen: dict[tuple[str, int], int] = {}

    for row_number, row in raw_rows:
        row_issues_start = len(issues)
        supplier_id = "" if _is_missing(row.get("Supplier_ID")) else str(row.get("Supplier_ID")).strip()
        supplier_name = "" if _is_missing(row.get("Supplier_Name")) else str(row.get("Supplier_Name")).strip()
        country = "" if _is_missing(row.get("Country")) else str(row.get("Country")).strip()
        if not supplier_id:
            issues.append(ValidationIssue(row_number, "Supplier_ID", "ERROR", "VALUE_REQUIRED", "Supplier_ID is required."))
        if not supplier_name:
            issues.append(ValidationIssue(row_number, "Supplier_Name", "ERROR", "VALUE_REQUIRED", "Supplier_Name is required."))
        if not country:
            issues.append(ValidationIssue(row_number, "Country", "ERROR", "VALUE_REQUIRED", "Country is required."))

        year = _parse_int(row.get("Year"), row_number, "Year", issues)
        if year is not None and (year < 2000 or year > 2100):
            issues.append(ValidationIssue(row_number, "Year", "ERROR", "YEAR_OUT_OF_RANGE", "Year must be between 2000 and 2100."))
            year = None
        financial = _parse_number(row.get("Financial_Stability_Score"), row_number, "Financial_Stability_Score", issues)
        delivery = _parse_number(row.get("Delivery_Performance_Score"), row_number, "Delivery_Performance_Score", issues)
        quality = _parse_number(row.get("Quality_Compliance_Score"), row_number, "Quality_Compliance_Score", issues)
        regulatory = _parse_number(row.get("Regulatory_Adherence_Score"), row_number, "Regulatory_Adherence_Score", issues)
        sustainability_raw = row.get("Sustainability_Score")
        if _is_missing(sustainability_raw):
            if sustainability_median is None:
                issues.append(ValidationIssue(row_number, "Sustainability_Score", "ERROR", "VALUE_REQUIRED", "Sustainability_Score is required when no dataset median is available."))
                sustainability = None
            else:
                sustainability = sustainability_median
                issues.append(ValidationIssue(row_number, "Sustainability_Score", "WARNING", "VALUE_IMPUTED", "Missing sustainability score was imputed using dataset median."))
        else:
            sustainability = _parse_number(sustainability_raw, row_number, "Sustainability_Score", issues)
        erp_transactions = _parse_int(row.get("ERP_Transactions"), row_number, "ERP_Transactions", issues, min_value=0)
        incidents_count = _parse_int(row.get("Incidents_Count"), row_number, "Incidents_Count", issues, min_value=0)
        region = None if _is_missing(row.get("Region")) else str(row.get("Region")).strip()
        industry = None if _is_missing(row.get("Industry")) else str(row.get("Industry")).strip()
        if not region:
            issues.append(ValidationIssue(row_number, "Region", "WARNING", "OPTIONAL_VALUE_MISSING", "Region is empty."))
        if not industry:
            issues.append(ValidationIssue(row_number, "Industry", "WARNING", "OPTIONAL_VALUE_MISSING", "Industry is empty."))

        has_error = any(issue.severity == "ERROR" for issue in issues[row_issues_start:])
        if has_error or year is None or financial is None or delivery is None or quality is None or regulatory is None or sustainability is None or erp_transactions is None or incidents_count is None:
            continue

        key = (supplier_id, year)
        if key in seen:
            issues.append(ValidationIssue(row_number, "Supplier_ID", "WARNING", "DUPLICATE_SUPPLIER_YEAR", f"Duplicate Supplier_ID + Year also appeared on row {seen[key]}; keeping the last occurrence."))
        seen[key] = row_number
        normalized_by_key[key] = NormalizedRow(
            supplier_id=supplier_id,
            supplier_name=supplier_name,
            country=country,
            region=region,
            industry=industry,
            year=year,
            financial_score=financial,
            delivery_score=delivery,
            quality_score=quality,
            regulatory_score=regulatory,
            sustainability_score=float(sustainability),
            erp_transactions=erp_transactions,
            incidents_count=incidents_count,
        )
    return list(normalized_by_key.values()), issues, len(df)


def _normalized_path(upload_path: Path) -> Path:
    return upload_path.with_suffix(upload_path.suffix + ".normalized.json")


def _to_response(dataset: DatasetUpload, rows: list[NormalizedRow], issues: list[ValidationIssue | DatasetValidationError]) -> DatasetValidationResponse:
    mapped_issues = [
        DatasetIssue(
            row_number=issue.row_number,
            column_name=issue.column_name,
            severity=issue.severity,
            error_code=issue.error_code,
            message=issue.message,
        )
        for issue in issues
    ]
    return DatasetValidationResponse(
        dataset_id=dataset.id,
        filename=dataset.original_filename,
        status=dataset.status,
        summary=DatasetSummary(
            total_rows=dataset.total_rows,
            valid_rows=dataset.valid_rows,
            invalid_rows=dataset.invalid_rows,
            warning_count=dataset.warning_count,
        ),
        issues=mapped_issues,
        preview=[DatasetPreviewRow(**asdict(row)) for row in rows[:8]],
    )


def _summary(dataset: DatasetUpload) -> DatasetSummary:
    return DatasetSummary(
        total_rows=dataset.total_rows,
        valid_rows=dataset.valid_rows,
        invalid_rows=dataset.invalid_rows,
        warning_count=dataset.warning_count,
    )


def list_dataset_history(db: Session, *, limit: int, offset: int) -> DatasetHistoryResponse:
    datasets, total = list_datasets(db, limit=limit, offset=offset)
    return DatasetHistoryResponse(
        items=[
            DatasetHistoryItem(
                dataset_id=dataset.id,
                filename=dataset.original_filename,
                status=dataset.status,
                summary=_summary(dataset),
                uploaded_at=dataset.uploaded_at,
                analyzed_at=dataset.analyzed_at,
            )
            for dataset in datasets
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def upload_and_validate_dataset(db: Session, file: UploadFile) -> DatasetValidationResponse:
    settings = get_settings()
    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise SupplierIQError("UNSUPPORTED_FILE_TYPE", "Only CSV and XLSX files are supported.", status.HTTP_400_BAD_REQUEST)
    settings.upload_directory.mkdir(parents=True, exist_ok=True)
    dataset_id = str(uuid.uuid4())
    stored_filename = f"{dataset_id}{extension}"
    upload_path = settings.upload_directory / stored_filename
    with upload_path.open("wb") as destination:
        shutil.copyfileobj(file.file, destination)
    if upload_path.stat().st_size > settings.max_upload_size_bytes:
        upload_path.unlink(missing_ok=True)
        raise SupplierIQError("FILE_TOO_LARGE", f"File exceeds {settings.max_upload_size_mb} MB.", status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)

    rows, issues, total_rows = validate_dataset_file(upload_path)
    blocking_errors = [issue for issue in issues if issue.severity == "ERROR"]
    status_value = "VALIDATION_FAILED" if blocking_errors else "VALIDATED"
    invalid_row_numbers = {issue.row_number for issue in blocking_errors if issue.row_number is not None}
    dataset = DatasetUpload(
        id=dataset_id,
        original_filename=original_name,
        stored_filename=stored_filename,
        status=status_value,
        total_rows=total_rows,
        valid_rows=len(rows),
        invalid_rows=len(invalid_row_numbers),
        warning_count=len([issue for issue in issues if issue.severity == "WARNING"]),
    )
    db.add(dataset)
    db.flush()
    db.add_all([DatasetValidationError(dataset_upload_id=dataset_id, **asdict(issue)) for issue in issues])
    _normalized_path(upload_path).write_text(json.dumps([asdict(row) for row in rows]), encoding="utf-8")
    db.commit()
    db.refresh(dataset)
    return _to_response(dataset, rows, issues)


def get_dataset_report(db: Session, dataset_id: str) -> DatasetValidationResponse:
    dataset = get_dataset(db, dataset_id)
    if not dataset:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Dataset not found.", status.HTTP_404_NOT_FOUND)
    upload_path = get_settings().upload_directory / dataset.stored_filename
    rows_data = json.loads(_normalized_path(upload_path).read_text(encoding="utf-8")) if _normalized_path(upload_path).exists() else []
    rows = [NormalizedRow(**row) for row in rows_data]
    return _to_response(dataset, rows, dataset.validation_errors)


def _normalized_rows_for_dataset(dataset: DatasetUpload) -> list[NormalizedRow]:
    upload_path = get_settings().upload_directory / dataset.stored_filename
    normalized_file = _normalized_path(upload_path)
    if not normalized_file.exists():
        raise SupplierIQError("NORMALIZED_DATA_NOT_FOUND", "Validated dataset rows were not found.", status.HTTP_409_CONFLICT)
    return [NormalizedRow(**row) for row in json.loads(normalized_file.read_text(encoding="utf-8"))]


def review_dataset_import(db: Session, dataset_id: str) -> DatasetReviewResponse:
    dataset = get_dataset(db, dataset_id)
    if not dataset:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Dataset not found.", status.HTTP_404_NOT_FOUND)
    has_errors = any(issue.severity == "ERROR" for issue in dataset.validation_errors)
    if dataset.status == "COMPLETED":
        raise SupplierIQError("DATASET_ALREADY_COMPLETED", "Completed datasets cannot be reviewed for analysis.", status.HTTP_409_CONFLICT)
    rows = _normalized_rows_for_dataset(dataset)

    created_suppliers = 0
    updated_suppliers: set[str] = set()
    created_scores = 0
    updated_scores = 0
    sample: list[DatasetReviewSupplier] = []
    seen_new_suppliers: set[str] = set()
    for row in rows:
        supplier = db.scalar(select(Supplier).where(Supplier.supplier_code == row.supplier_id))
        supplier_exists = supplier is not None or row.supplier_id in seen_new_suppliers
        if supplier_exists:
            updated_suppliers.add(row.supplier_id)
        else:
            created_suppliers += 1
            seen_new_suppliers.add(row.supplier_id)
        score_exists = False
        if supplier is not None:
            score_exists = db.scalar(
                select(SupplierYearlyScore.id).where(
                    SupplierYearlyScore.supplier_id == supplier.id,
                    SupplierYearlyScore.year == row.year,
                )
            ) is not None
        if score_exists:
            updated_scores += 1
            action = "UPDATE_SCORE"
        else:
            created_scores += 1
            action = "CREATE_SCORE"
        if len(sample) < 8:
            sample.append(DatasetReviewSupplier(supplier_id=row.supplier_id, supplier_name=row.supplier_name, year=row.year, action=action))

    return DatasetReviewResponse(
        dataset_id=dataset.id,
        status=dataset.status,
        can_analyze=not has_errors and dataset.status == "VALIDATED",
        total_valid_rows=len(rows),
        created_suppliers=created_suppliers,
        updated_suppliers=len(updated_suppliers),
        created_scores=created_scores,
        updated_scores=updated_scores,
        sample=sample,
    )


def analyze_dataset(db: Session, dataset_id: str) -> DatasetAnalysisResponse:
    dataset = get_dataset(db, dataset_id)
    if not dataset:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Dataset not found.", status.HTTP_404_NOT_FOUND)
    if dataset.status == "COMPLETED":
        raise SupplierIQError("DATASET_ALREADY_COMPLETED", "Completed datasets cannot be analyzed again.", status.HTTP_409_CONFLICT)
    if any(issue.severity == "ERROR" for issue in dataset.validation_errors):
        raise SupplierIQError("DATASET_VALIDATION_FAILED", "The dataset contains blocking validation errors.", status.HTTP_400_BAD_REQUEST)
    rows = _normalized_rows_for_dataset(dataset)

    imported_suppliers: set[str] = set()
    imported_scores = 0
    created_suppliers = 0
    updated_suppliers: set[str] = set()
    created_scores = 0
    updated_scores = 0
    try:
        dataset.status = "ANALYZING"
        db.flush()
        for row in rows:
            country = get_or_create_country(db, row.country, row.region)
            existing_supplier = db.scalar(select(Supplier).where(Supplier.supplier_code == row.supplier_id))
            supplier = get_or_create_supplier(db, row.supplier_id, row.supplier_name, country, row.region, row.industry)
            if existing_supplier:
                updated_suppliers.add(row.supplier_id)
            else:
                created_suppliers += 1
            imported_suppliers.add(row.supplier_id)
            mcdm_score, risk_category = calculate_score_and_category(
                financial_score=row.financial_score,
                delivery_score=row.delivery_score,
                quality_score=row.quality_score,
                regulatory_score=row.regulatory_score,
                sustainability_score=row.sustainability_score,
            )
            score = db.scalar(
                select(SupplierYearlyScore).where(
                    SupplierYearlyScore.supplier_id == supplier.id,
                    SupplierYearlyScore.year == row.year,
                )
            )
            if not score:
                score = SupplierYearlyScore(supplier=supplier, year=row.year)
                db.add(score)
                created_scores += 1
            else:
                updated_scores += 1
            score.financial_score = row.financial_score
            score.delivery_score = row.delivery_score
            score.quality_score = row.quality_score
            score.regulatory_score = row.regulatory_score
            score.sustainability_score = row.sustainability_score
            score.erp_transactions = row.erp_transactions
            score.incidents_count = row.incidents_count
            score.mcdm_score = mcdm_score
            score.risk_category = risk_category
            score.formula_version = FORMULA_VERSION
            score.dataset_upload_id = dataset.id
            imported_scores += 1
        dataset.status = "COMPLETED"
        dataset.analyzed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        dataset = get_dataset(db, dataset_id)
        if dataset:
            dataset.status = "FAILED"
            db.commit()
        raise
    return DatasetAnalysisResponse(
        dataset_id=dataset.id,
        status=dataset.status,
        imported_suppliers=len(imported_suppliers),
        imported_scores=imported_scores,
        created_suppliers=created_suppliers,
        updated_suppliers=len(updated_suppliers),
        created_scores=created_scores,
        updated_scores=updated_scores,
        formula_version=FORMULA_VERSION,
    )


def delete_dataset(db: Session, dataset_id: str) -> None:
    dataset = get_dataset(db, dataset_id)
    if not dataset:
        raise SupplierIQError("RESOURCE_NOT_FOUND", "Dataset not found.", status.HTTP_404_NOT_FOUND)
    if dataset.status in {"COMPLETED", "ANALYZING"}:
        raise SupplierIQError("DATASET_DELETE_NOT_ALLOWED", "Only failed or unprocessed datasets can be deleted.", status.HTTP_409_CONFLICT)
    upload_path = get_settings().upload_directory / dataset.stored_filename
    normalized_path = _normalized_path(upload_path)
    db.delete(dataset)
    db.commit()
    upload_path.unlink(missing_ok=True)
    normalized_path.unlink(missing_ok=True)
