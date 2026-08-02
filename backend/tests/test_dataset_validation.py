from pathlib import Path

import pandas as pd
import pytest

from app.core.exceptions import SupplierIQError
from app.services.dataset_service import REQUIRED_COLUMNS, validate_dataset_file


def _valid_rows() -> list[dict[str, object]]:
    return [
        {
            "Supplier_ID": "SUP-X1",
            "Supplier_Name": "Example One",
            "Country": "Turkey",
            "Region": "EMEA",
            "Industry": "Automotive",
            "Year": 2026,
            "Financial_Stability_Score": 80,
            "Delivery_Performance_Score": 78,
            "Quality_Compliance_Score": 82,
            "Regulatory_Adherence_Score": 76,
            "Sustainability_Score": 74,
            "ERP_Transactions": 120,
            "Incidents_Count": 1,
        },
        {
            "Supplier_ID": "SUP-X2",
            "Supplier_Name": "Example Two",
            "Country": "Germany",
            "Region": "EMEA",
            "Industry": "Metals",
            "Year": 2026,
            "Financial_Stability_Score": 60,
            "Delivery_Performance_Score": 62,
            "Quality_Compliance_Score": 61,
            "Regulatory_Adherence_Score": 64,
            "Sustainability_Score": 66,
            "ERP_Transactions": 80,
            "Incidents_Count": 3,
        },
    ]


def _write_csv(path: Path, rows: list[dict[str, object]]) -> Path:
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def test_valid_csv(tmp_path: Path) -> None:
    rows, issues, total = validate_dataset_file(_write_csv(tmp_path / "valid.csv", _valid_rows()))
    assert total == 2
    assert len(rows) == 2
    assert not [issue for issue in issues if issue.severity == "ERROR"]


def test_valid_xlsx(tmp_path: Path) -> None:
    path = tmp_path / "valid.xlsx"
    pd.DataFrame(_valid_rows()).to_excel(path, index=False)
    rows, issues, _ = validate_dataset_file(path)
    assert len(rows) == 2
    assert not [issue for issue in issues if issue.severity == "ERROR"]


def test_missing_required_column(tmp_path: Path) -> None:
    rows = _valid_rows()
    for row in rows:
        row.pop("Country")
    normalized, issues, _ = validate_dataset_file(_write_csv(tmp_path / "missing.csv", rows))
    assert normalized == []
    assert any(issue.error_code == "MISSING_COLUMN" and issue.column_name == "Country" for issue in issues)


def test_missing_sustainability_imputation(tmp_path: Path) -> None:
    rows = _valid_rows()
    rows[1]["Sustainability_Score"] = ""
    normalized, issues, _ = validate_dataset_file(_write_csv(tmp_path / "impute.csv", rows))
    assert len(normalized) == 2
    assert normalized[1].sustainability_score == 74
    assert any(issue.error_code == "VALUE_IMPUTED" for issue in issues)


def test_duplicate_supplier_year(tmp_path: Path) -> None:
    rows = _valid_rows()
    rows.append({**rows[0], "Supplier_Name": "Example One Updated", "Financial_Stability_Score": 90})
    normalized, issues, _ = validate_dataset_file(_write_csv(tmp_path / "duplicate.csv", rows))
    assert len(normalized) == 2
    assert any(row.supplier_name == "Example One Updated" for row in normalized)
    assert any(issue.error_code == "DUPLICATE_SUPPLIER_YEAR" for issue in issues)


def test_score_over_100(tmp_path: Path) -> None:
    rows = _valid_rows()
    rows[0]["Delivery_Performance_Score"] = 101
    normalized, issues, _ = validate_dataset_file(_write_csv(tmp_path / "bad_score.csv", rows))
    assert len(normalized) == 1
    assert any(issue.error_code == "SCORE_OUT_OF_RANGE" for issue in issues)


def test_negative_incident_count(tmp_path: Path) -> None:
    rows = _valid_rows()
    rows[0]["Incidents_Count"] = -1
    normalized, issues, _ = validate_dataset_file(_write_csv(tmp_path / "bad_incidents.csv", rows))
    assert len(normalized) == 1
    assert any(issue.error_code == "NEGATIVE_VALUE" for issue in issues)


def test_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text(",".join(REQUIRED_COLUMNS) + "\n", encoding="utf-8")
    with pytest.raises(SupplierIQError):
        validate_dataset_file(path)


def test_unsupported_file_type(tmp_path: Path) -> None:
    path = tmp_path / "bad.txt"
    path.write_text("bad", encoding="utf-8")
    with pytest.raises(SupplierIQError):
        validate_dataset_file(path)
