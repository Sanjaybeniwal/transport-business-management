"""Phase 1 tests: Health check, JWT login, refresh, /me, and admin RBAC."""

import os
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_test_users():
    get_settings.cache_clear()
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    db.users.delete_many({})
    db.users.insert_many(
        [
            {
                "username": "admin_test",
                "full_name": "Admin Test",
                "email": "admin@buts.local",
                "password_hash": hash_password("Secret123!"),
                "role": "admin",
                "is_active": True,
            },
            {
                "username": "viewer_test",
                "full_name": "Viewer Test",
                "email": None,
                "password_hash": hash_password("Secret123!"),
                "role": "viewer",
                "is_active": True,
            },
        ]
    )
    yield
    sync_client.drop_database(settings.DATABASE_NAME)
    sync_client.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_login_and_me_and_refresh(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_test", "password": "Secret123!"},
    )
    assert res.status_code == 200
    tokens = res.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["user"]["username"] == "admin_test"
    assert tokens["user"]["role"] == "admin"

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["username"] == "admin_test"

    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]


def test_invalid_login_rejected(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_test", "password": "WrongPassword"},
    )
    assert res.status_code == 401


def test_rbac_blocks_non_admin_user_management(client: TestClient):
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer_test", "password": "Secret123!"},
    )
    token = login_res.json()["access_token"]
    res = client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403
