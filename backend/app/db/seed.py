from pathlib import Path

from app.core.config import get_settings
from app.db import base  # noqa: F401
from app.db.session import SessionLocal
from app.models.dataset_upload import DatasetUpload
from app.models.supplier_score import SupplierYearlyScore
from app.repositories.supplier_repository import get_or_create_country, get_or_create_supplier
from app.services.auth_service import ensure_user
from app.services.dataset_service import validate_dataset_file
from app.services.scoring_service import FORMULA_VERSION, calculate_score_and_category


def seed() -> None:
    settings = get_settings()
    sample_path = Path(__file__).resolve().parents[3] / "sample-data" / "supplier_dataset_sample.csv"
    rows, issues, _ = validate_dataset_file(sample_path)
    errors = [issue for issue in issues if issue.severity == "ERROR"]
    if errors:
        messages = "; ".join(issue.message for issue in errors)
        raise RuntimeError(f"Seed data is invalid: {messages}")

    with SessionLocal() as db:
        ensure_user(
            db,
            email=settings.initial_admin_email,
            password=settings.initial_admin_password,
            full_name=settings.initial_admin_name,
            role="admin",
        )
        dataset = DatasetUpload(
            id="seed-supplieriq-phase1-000000000001",
            original_filename=sample_path.name,
            stored_filename=sample_path.name,
            status="COMPLETED",
            total_rows=len(rows),
            valid_rows=len(rows),
            invalid_rows=0,
            warning_count=len([issue for issue in issues if issue.severity == "WARNING"]),
        )
        existing = db.get(DatasetUpload, dataset.id)
        if not existing:
            db.add(dataset)
        else:
            dataset = existing
        for row in rows:
            country = get_or_create_country(db, row.country, row.region)
            supplier = get_or_create_supplier(db, row.supplier_id, row.supplier_name, country, row.region, row.industry)
            mcdm_score, risk_category = calculate_score_and_category(
                financial_score=row.financial_score,
                delivery_score=row.delivery_score,
                quality_score=row.quality_score,
                regulatory_score=row.regulatory_score,
                sustainability_score=row.sustainability_score,
            )
            score = next((item for item in supplier.yearly_scores if item.year == row.year), None)
            if not score:
                score = SupplierYearlyScore(supplier=supplier, year=row.year)
                db.add(score)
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
        db.commit()
    print("Seed data imported.")


if __name__ == "__main__":
    get_settings().upload_directory.mkdir(parents=True, exist_ok=True)
    seed()
