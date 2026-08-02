from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.auth_service import ensure_user


def _dataset_file(tmp_path: Path) -> Path:
    rows = [
        {
            "Supplier_ID": "SUP-TR",
            "Supplier_Name": "Turkey Supplier",
            "Country": "Turkey",
            "Region": "EMEA",
            "Industry": "Automotive",
            "Year": 2026,
            "Financial_Stability_Score": 85,
            "Delivery_Performance_Score": 80,
            "Quality_Compliance_Score": 82,
            "Regulatory_Adherence_Score": 78,
            "Sustainability_Score": 76,
            "ERP_Transactions": 200,
            "Incidents_Count": 1,
        },
        {
            "Supplier_ID": "SUP-DE",
            "Supplier_Name": "Germany Supplier",
            "Country": "Germany",
            "Region": "EMEA",
            "Industry": "Metals",
            "Year": 2026,
            "Financial_Stability_Score": 70,
            "Delivery_Performance_Score": 72,
            "Quality_Compliance_Score": 71,
            "Regulatory_Adherence_Score": 74,
            "Sustainability_Score": 76,
            "ERP_Transactions": 100,
            "Incidents_Count": 2,
        },
    ]
    path = tmp_path / "country_dataset.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def _upload_and_analyze(client: TestClient, path: Path, auth_headers: dict[str, str]) -> None:
    with path.open("rb") as handle:
        response = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert response.status_code == 201, response.text
    analyze = client.post(f"/api/v1/datasets/{response.json()['dataset_id']}/analyze", headers=auth_headers)
    assert analyze.status_code == 200, analyze.text


def test_country_risk_list_and_detail(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    response = client.get("/api/v1/countries/risk", headers=auth_headers)
    detail = client.get("/api/v1/countries/Turkey/risk", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert detail.status_code == 200
    assert detail.json()["country"] == "Turkey"
    assert detail.json()["supplier_count"] == 1
    assert detail.json()["category"] == "Medium"


def test_country_risk_update_recalculates_category(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    response = client.patch(
        "/api/v1/countries/Turkey/risk",
        json={
            "political_score": 90,
            "economic_score": 90,
            "logistics_score": 90,
            "natural_disaster_score": 90,
            "trade_score": 90,
            "currency_score": 90,
            "trend": "Worsening",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["overall_score"] == 90
    assert response.json()["category"] == "Critical"
    assert response.json()["trend"] == "Worsening"


def test_viewer_cannot_update_country_risk(
    client: TestClient,
    tmp_path: Path,
    auth_headers: dict[str, str],
    db_session: Session,
) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    ensure_user(db_session, email="country-viewer@example.com", password="strong-password", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "country-viewer@example.com", "password": "strong-password"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.patch("/api/v1/countries/Turkey/risk", json={"political_score": 80}, headers=viewer_headers)

    assert response.status_code == 403
