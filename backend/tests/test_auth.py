"""Authentication, JWT rotation, revocation, and RBAC security tests."""
from __future__ import annotations

from datetime import timedelta

from app.core.security import create_token


def test_register_login_me_and_logout(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Clara Test",
            "email": "clara@test.ai",
            "password": "Password123",
            "confirm_password": "Password123",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201
    tokens = reg.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "clara@test.ai"
    assert me.json()["role"] == "user"

    # Refresh token rotates
    ref = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()
    assert new_tokens["access_token"] != tokens["access_token"]

    # Old refresh token is now revoked
    old_ref = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert old_ref.status_code == 401

    # Logout revokes access token
    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200
    after_logout = client.get("/api/auth/me", headers=headers)
    assert after_logout.status_code == 401


def test_invalid_credentials_and_expired_token(client):
    bad = client.post("/api/auth/login", json={"email": "clara@test.ai", "password": "WrongPassword"})
    assert bad.status_code == 401

    expired = create_token(subject="fake-id", role="user", expires_delta=timedelta(seconds=-10))
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired['token']}"})
    assert res.status_code == 401


def test_admin_rbac_enforcement(client, user_headers, admin_headers):
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/admin/users", headers=user_headers).status_code == 403
    assert client.get("/api/admin/metrics", headers=user_headers).status_code == 403
    assert client.get("/api/admin/models", headers=user_headers).status_code == 403

    assert client.get("/api/admin/users", headers=admin_headers).status_code == 200
    metrics = client.get("/api/admin/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    assert metrics.json()["total_users"] >= 1
    models = client.get("/api/admin/models", headers=admin_headers)
    assert models.status_code == 200
    assert len(models.json()) == 3
