from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.auth_service import ensure_user


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_admin_can_create_list_and_update_users(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = client.post(
        "/api/v1/users",
        json={
            "email": "Analyst@Example.com",
            "password": "strong-password",
            "full_name": "Risk Analyst",
            "role": "analyst",
        },
        headers=auth_headers,
    )

    assert created.status_code == 201
    user = created.json()
    assert user["email"] == "analyst@example.com"
    assert user["role"] == "analyst"
    assert user["is_active"] is True

    listed = client.get("/api/v1/users", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    updated = client.patch(
        f"/api/v1/users/{user['id']}",
        json={"full_name": "Read Only User", "role": "viewer", "is_active": False},
        headers=auth_headers,
    )

    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Read Only User"
    assert updated.json()["role"] == "viewer"
    assert updated.json()["is_active"] is False


def test_duplicate_user_email_returns_409(client: TestClient, auth_headers: dict[str, str]) -> None:
    payload = {
        "email": "duplicate@example.com",
        "password": "strong-password",
        "full_name": "Duplicate",
        "role": "viewer",
    }

    first = client.post("/api/v1/users", json=payload, headers=auth_headers)
    second = client.post("/api/v1/users", json=payload, headers=auth_headers)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "USER_ALREADY_EXISTS"


def test_non_admin_cannot_manage_users(client: TestClient, db_session: Session) -> None:
    ensure_user(db_session, email="analyst@example.com", password="strong-password", role="analyst")
    db_session.commit()
    headers = _login(client, "analyst@example.com", "strong-password")

    response = client.get("/api/v1/users", headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_last_active_admin_cannot_be_deactivated_or_demoted(client: TestClient, auth_headers: dict[str, str]) -> None:
    users = client.get("/api/v1/users", headers=auth_headers).json()["items"]
    admin_id = next(user["id"] for user in users if user["email"] == "admin@example.com")

    deactivate = client.patch(f"/api/v1/users/{admin_id}", json={"is_active": False}, headers=auth_headers)
    demote = client.patch(f"/api/v1/users/{admin_id}", json={"role": "viewer"}, headers=auth_headers)

    assert deactivate.status_code == 409
    assert deactivate.json()["error"]["code"] == "LAST_ADMIN_REQUIRED"
    assert demote.status_code == 409
    assert demote.json()["error"]["code"] == "LAST_ADMIN_REQUIRED"


def test_inactive_user_cannot_login_after_deactivation(
    client: TestClient,
    db_session: Session,
    auth_headers: dict[str, str],
) -> None:
    user = ensure_user(db_session, email="inactive@example.com", password="strong-password", role="viewer")
    db_session.commit()

    response = client.patch(f"/api/v1/users/{user.id}", json={"is_active": False}, headers=auth_headers)
    login = client.post("/api/v1/auth/login", json={"email": "inactive@example.com", "password": "strong-password"})

    assert response.status_code == 200
    assert login.status_code == 403
    assert login.json()["error"]["code"] == "USER_INACTIVE"
