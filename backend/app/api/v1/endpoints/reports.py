import csv
import io

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services.dataset_service import get_dataset_report
from app.services.supplier_service import list_suppliers

router = APIRouter()


def _csv_response(filename: str, rows: list[dict[str, object]]) -> StreamingResponse:
    buffer = io.StringIO()
    if rows:
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    else:
        buffer.write("")
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/suppliers.csv")
def supplier_report_csv(
    year: int | None = Query(default=None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    data = list_suppliers(db, year, None, None, None, "mcdm_score", "asc", 500, 0)
    rows = [
        {
            "supplier_code": item.supplier_code,
            "name": item.name,
            "country": item.country.name,
            "industry": item.industry or "",
            "year": item.score.year,
            "mcdm_score": item.score.mcdm_score,
            "risk_category": item.score.risk_category,
            "incidents_count": item.score.incidents_count,
            "workflow_status": item.workflow.status,
            "watchlist": item.workflow.watchlist,
            "owner": item.workflow.owner or "",
            "review_due_date": item.workflow.review_due_date or "",
        }
        for item in data.items
    ]
    suffix = year or "latest"
    return _csv_response(f"supplieriq_suppliers_{suffix}.csv", rows)


@router.get("/datasets/{dataset_id}/validation.csv")
def dataset_validation_report_csv(
    dataset_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> StreamingResponse:
    report = get_dataset_report(db, dataset_id)
    rows = [
        {
            "row_number": issue.row_number or "",
            "column_name": issue.column_name or "",
            "severity": issue.severity,
            "error_code": issue.error_code,
            "message": issue.message,
        }
        for issue in report.issues
    ]
    return _csv_response(f"supplieriq_dataset_{dataset_id}_validation.csv", rows)
