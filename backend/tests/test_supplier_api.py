from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.services.auth_service import ensure_user


def _dataset_file(tmp_path: Path, suffix: str = ".csv") -> Path:
    rows = [
        {
            "Supplier_ID": "SUP-A1",
            "Supplier_Name": "Atlas API",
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
            "Supplier_ID": "SUP-A2",
            "Supplier_Name": "Delta API",
            "Country": "Germany",
            "Region": "EMEA",
            "Industry": "Metals",
            "Year": 2026,
            "Financial_Stability_Score": 45,
            "Delivery_Performance_Score": 50,
            "Quality_Compliance_Score": 48,
            "Regulatory_Adherence_Score": 46,
            "Sustainability_Score": 44,
            "ERP_Transactions": 100,
            "Incidents_Count": 7,
        },
    ]
    path = tmp_path / f"api_dataset{suffix}"
    if suffix == ".xlsx":
        pd.DataFrame(rows).to_excel(path, index=False)
    else:
        pd.DataFrame(rows).to_csv(path, index=False)
    return path


def _upload_and_analyze(client: TestClient, path: Path, auth_headers: dict[str, str]) -> str:
    with path.open("rb") as handle:
        response = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert response.status_code == 201, response.text
    dataset_id = response.json()["dataset_id"]
    response = client.post(f"/api/v1/datasets/{dataset_id}/analyze", headers=auth_headers)
    assert response.status_code == 200, response.text
    return dataset_id


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_dataset_upload_and_analyze(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    path = _dataset_file(tmp_path)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["dataset_id"]

    history_before = client.get("/api/v1/datasets", headers=auth_headers)
    assert history_before.status_code == 200
    assert history_before.json()["total"] == 1
    assert history_before.json()["items"][0]["status"] == "VALIDATED"

    analyze = client.post(f"/api/v1/datasets/{dataset_id}/analyze", headers=auth_headers)
    assert analyze.status_code == 200, analyze.text
    assert analyze.json()["created_suppliers"] == 2
    assert analyze.json()["created_scores"] == 2
    assert analyze.json()["updated_suppliers"] == 0
    assert analyze.json()["updated_scores"] == 0

    detail = client.get(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "COMPLETED"
    assert detail.json()["summary"]["valid_rows"] == 2


def test_dataset_reanalysis_reports_updates(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    path = _dataset_file(tmp_path)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["dataset_id"]

    analyze = client.post(f"/api/v1/datasets/{dataset_id}/analyze", headers=auth_headers)

    assert analyze.status_code == 200, analyze.text
    assert analyze.json()["created_suppliers"] == 0
    assert analyze.json()["updated_suppliers"] == 2
    assert analyze.json()["created_scores"] == 0
    assert analyze.json()["updated_scores"] == 2


def test_dataset_review_reports_pending_import_impact(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    path = _dataset_file(tmp_path)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201, upload.text

    review = client.get(f"/api/v1/datasets/{upload.json()['dataset_id']}/review", headers=auth_headers)

    assert review.status_code == 200
    assert review.json()["can_analyze"] is True
    assert review.json()["created_suppliers"] == 2
    assert review.json()["updated_suppliers"] == 0
    assert review.json()["created_scores"] == 2
    assert review.json()["updated_scores"] == 0
    assert review.json()["sample"][0]["action"] == "CREATE_SCORE"


def test_dataset_review_reports_updates_for_existing_scores(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    path = _dataset_file(tmp_path)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201, upload.text

    review = client.get(f"/api/v1/datasets/{upload.json()['dataset_id']}/review", headers=auth_headers)

    assert review.status_code == 200
    assert review.json()["created_suppliers"] == 0
    assert review.json()["updated_suppliers"] == 2
    assert review.json()["created_scores"] == 0
    assert review.json()["updated_scores"] == 2
    assert review.json()["sample"][0]["action"] == "UPDATE_SCORE"


def test_completed_dataset_cannot_be_analyzed_again(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    dataset_id = _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    response = client.post(f"/api/v1/datasets/{dataset_id}/analyze", headers=auth_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DATASET_ALREADY_COMPLETED"


def test_delete_validation_failed_dataset(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    path = _dataset_file(tmp_path)
    df = pd.read_csv(path)
    df = df.drop(columns=["Country"])
    df.to_csv(path, index=False)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201
    dataset_id = upload.json()["dataset_id"]
    assert upload.json()["status"] == "VALIDATION_FAILED"

    deleted = client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)
    detail = client.get(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)

    assert deleted.status_code == 204
    assert detail.status_code == 404


def test_completed_dataset_cannot_be_deleted(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    dataset_id = _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    response = client.delete(f"/api/v1/datasets/{dataset_id}", headers=auth_headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DATASET_DELETE_NOT_ALLOWED"


def test_viewer_cannot_delete_dataset(client: TestClient, tmp_path: Path, auth_headers: dict[str, str], db_session) -> None:
    path = _dataset_file(tmp_path)
    with path.open("rb") as handle:
        upload = client.post("/api/v1/datasets", files={"file": (path.name, handle, "text/csv")}, headers=auth_headers)
    assert upload.status_code == 201
    ensure_user(db_session, email="dataset-viewer@example.com", password="strong-password", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "dataset-viewer@example.com", "password": "strong-password"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.delete(f"/api/v1/datasets/{upload.json()['dataset_id']}", headers=viewer_headers)

    assert response.status_code == 403


def test_dataset_history_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/datasets")

    assert response.status_code == 401


def test_xlsx_upload(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    with _dataset_file(tmp_path, ".xlsx").open("rb") as handle:
        response = client.post(
            "/api/v1/datasets",
            files={"file": ("api_dataset.xlsx", handle, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            headers=auth_headers,
        )
    assert response.status_code == 201
    assert response.json()["summary"]["valid_rows"] == 2


def test_supplier_list_detail_dashboard(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    supplier_list = client.get("/api/v1/suppliers?year=2026", headers=auth_headers)
    assert supplier_list.status_code == 200
    assert supplier_list.json()["total"] == 2
    assert supplier_list.json()["items"][0]["workflow"]["status"] == "ACTIVE"
    detail = client.get("/api/v1/suppliers/SUP-A1?year=2026", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["selected_year"]["risk_category"] == "Low"
    assert detail.json()["workflow"]["watchlist"] is False
    dashboard = client.get("/api/v1/dashboard/summary?year=2026", headers=auth_headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["total_suppliers"] == 2


def test_supplier_workflow_update(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    update = client.patch(
        "/api/v1/suppliers/SUP-A1/workflow",
        json={
            "status": "UNDER_REVIEW",
            "watchlist": True,
            "owner": "Merve T.",
            "review_due_date": "2026-08-15",
            "notes": "Review delivery recovery plan.",
        },
        headers=auth_headers,
    )
    detail = client.get("/api/v1/suppliers/SUP-A1?year=2026", headers=auth_headers)

    assert update.status_code == 200, update.text
    assert update.json()["status"] == "UNDER_REVIEW"
    assert update.json()["watchlist"] is True
    assert detail.json()["workflow"]["owner"] == "Merve T."


def test_viewer_cannot_update_supplier_workflow(client: TestClient, tmp_path: Path, auth_headers: dict[str, str], db_session) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    ensure_user(db_session, email="workflow-viewer@example.com", password="strong-password", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "workflow-viewer@example.com", "password": "strong-password"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.patch("/api/v1/suppliers/SUP-A1/workflow", json={"watchlist": True}, headers=viewer_headers)

    assert response.status_code == 403


def test_unknown_supplier_returns_404(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/suppliers/UNKNOWN", headers=auth_headers)
    assert response.status_code == 404
