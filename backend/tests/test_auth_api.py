from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.auth_service import ensure_user


def test_login_and_me(client: TestClient, db_session: Session) -> None:
    ensure_user(db_session, email="viewer@example.com", password="secret", full_name="Viewer User", role="viewer")
    db_session.commit()

    login = client.post("/api/v1/auth/login", json={"email": "viewer@example.com", "password": "secret"})

    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "viewer@example.com"
    assert me.json()["role"] == "viewer"


def test_invalid_login_returns_401(client: TestClient, db_session: Session) -> None:
    ensure_user(db_session, email="viewer@example.com", password="secret", full_name="Viewer User", role="viewer")
    db_session.commit()

    response = client.post("/api/v1/auth/login", json={"email": "viewer@example.com", "password": "wrong"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_protected_endpoint_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/suppliers")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_invalid_bearer_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-token"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_viewer_can_read_supplier_list(client: TestClient, db_session: Session) -> None:
    ensure_user(db_session, email="reader@example.com", password="secret", full_name="Reader User", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "reader@example.com", "password": "secret"})
    token = login.json()["access_token"]

    response = client.get("/api/v1/suppliers", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_viewer_cannot_upload_dataset(client: TestClient, db_session: Session) -> None:
    ensure_user(db_session, email="readonly@example.com", password="secret", full_name="Read Only", role="viewer")
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": "readonly@example.com", "password": "secret"})
    token = login.json()["access_token"]

    response = client.post(
        "/api/v1/datasets",
        files={"file": ("empty.csv", b"Supplier_ID\n", "text/csv")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
