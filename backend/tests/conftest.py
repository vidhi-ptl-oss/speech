"""Shared pytest fixtures using an isolated temporary SQLite database and upload directory."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = Path(tempfile.mkdtemp(prefix="voxsense_test_"))
os.environ["APP_ENV"] = "test"
os.environ["AUTH_REQUIRED"] = "true"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_DIR / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(_TMP_DIR / "uploads")
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-pytest-suite-only-123456"
os.environ["HF_OFFLINE"] = "true"
os.environ["AUDIO_EMOTION_MODEL_PATH"] = str(_TMP_DIR / "nonexistent_model.joblib")
os.environ["INITIAL_ADMIN_PASSWORD"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models.entities import User  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    init_db()
    with SessionLocal() as db:
        if not db.query(User).filter(User.email == "admin@test.ai").first():
            db.add(
                User(
                    full_name="Test Admin",
                    email="admin@test.ai",
                    password_hash=hash_password("AdminPass123"),
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str, password: str = "UserPass123", name: str = "Test User") -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "accept_terms": True,
        },
    )
    if res.status_code == 409:
        res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code in (200, 201), res.text
    return res.json()


@pytest.fixture()
def user_headers(client: TestClient) -> dict:
    data = register_and_login(client, "alice@test.ai", "AlicePass123", "Alice Tester")
    return {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture()
def other_user_headers(client: TestClient) -> dict:
    data = register_and_login(client, "bob@test.ai", "BobPass123", "Bob Tester")
    return {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture()
def admin_headers(client: TestClient) -> dict:
    res = client.post("/api/auth/login", json={"email": "admin@test.ai", "password": "AdminPass123"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
