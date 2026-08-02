from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.auth_service import ensure_user
from tests.test_supplier_api import _dataset_file, _upload_and_analyze


def test_generate_and_list_recommendations(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)

    generated = client.post("/api/v1/recommendations/suppliers/SUP-A2/generate?year=2026", headers=auth_headers)
    listed = client.get("/api/v1/recommendations?supplier_code=SUP-A2&year=2026", headers=auth_headers)

    assert generated.status_code == 200, generated.text
    assert generated.json()["total"] >= 1
    assert any(item["recommendation_type"] == "HIGH_RISK_REVIEW" for item in generated.json()["items"])
    assert listed.status_code == 200
    assert listed.json()["total"] == generated.json()["total"]


def test_update_recommendation_status(client: TestClient, tmp_path: Path, auth_headers: dict[str, str]) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    generated = client.post("/api/v1/recommendations/suppliers/SUP-A2/generate?year=2026", headers=auth_headers)
    recommendation_id = generated.json()["items"][0]["id"]

    updated = client.patch(f"/api/v1/recommendations/{recommendation_id}", json={"status": "ACCEPTED"}, headers=auth_headers)

    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "ACCEPTED"


def test_viewer_cannot_generate_recommendations(
    client: TestClient,
    tmp_path: Path,
    auth_headers: dict[str, str],
    db_session: Session,
) -> None:
    _upload_and_analyze(client, _dataset_file(tmp_path), auth_headers)
    ensure_user(db_session, email="recommendation-viewer@example.com", password="strong-password", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "recommendation-viewer@example.com", "password": "strong-password"})
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.post("/api/v1/recommendations/suppliers/SUP-A2/generate?year=2026", headers=viewer_headers)

    assert response.status_code == 403
