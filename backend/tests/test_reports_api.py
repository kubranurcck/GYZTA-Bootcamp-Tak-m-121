from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from tests.test_supplier_api import _dataset_file, _upload_and_analyze


def test_supplier_csv_report(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    response = client.get("/api/v1/reports/suppliers.csv?year=2026", headers=auth_headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "supplier_code,name,country" in response.text
    assert "SUP-A1" in response.text


def test_dataset_validation_csv_report(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    path = _dataset_file(tmp_path)
    df = pd.read_csv(path).drop(columns=["Country"])
    df.to_csv(path, index=False)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201

    response = client.get(f"/api/v1/reports/datasets/{upload.json()['dataset_id']}/validation.csv", headers=auth_headers)

    assert response.status_code == 200
    assert "MISSING_COLUMN" in response.text


def test_report_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/reports/suppliers.csv?year=2026")

    assert response.status_code == 401
