"""Tests for Public Website CMS (beniwallogistics.com) & Admin Inquiry Management."""

import os
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    os.environ["BOT_MIN_FORM_SECONDS"] = "0"
    get_settings.cache_clear()
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in ("users", "site_settings", "site_inquiries"):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "admin_web",
                "full_name": "Site Admin",
                "password_hash": hash_password("Secret123!"),
                "role": "admin",
                "is_active": True,
            },
            {
                "username": "ops_web",
                "full_name": "Ops Staff",
                "password_hash": hash_password("Secret123!"),
                "role": "operations",
                "is_active": True,
            },
        ]
    )
    yield
    os.environ.pop("BOT_MIN_FORM_SECONDS", None)
    get_settings.cache_clear()
    sync_client.drop_database(settings.DATABASE_NAME)
    sync_client.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _auth(client: TestClient, username: str) -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "Secret123!"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_public_website_and_admin_cms_flow(client: TestClient):
    # 1. Public settings accessible without auth & defaults to Beniwal Logistics
    pub = client.get("/api/v1/website/public")
    assert pub.status_code == 200
    pub_data = pub.json()
    assert pub_data["company_name"] == "Beniwal Logistics"
    assert pub_data["domain"] == "beniwallogistics.com"
    assert pub_data["form_token"]

    # 2. Public visitor submits quote inquiry with valid form_token & empty honeypot
    inq1 = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Ramesh Gupta",
            "company": "Apex Packaging",
            "phone": "+91 98111 22334",
            "from_location": "Bhiwandi",
            "to_location": "Ludhiana",
            "vehicle_type": "32ft MXL",
            "weight_or_load": "16 MT",
            "message": "Need truck tomorrow morning",
            "form_token": pub_data["form_token"],
            "company_website": "",
        },
    )
    assert inq1.status_code == 201
    inq_id = inq1.json()["id"]
    assert inq1.json()["status"] == "NEW"

    # 3. Non-admin operations user blocked from Admin Website CMS
    ops_headers = _auth(client, "ops_web")
    assert client.get("/api/v1/website/admin/settings", headers=ops_headers).status_code == 403
    assert client.get("/api/v1/website/admin/inquiries", headers=ops_headers).status_code == 403

    # 4. Admin updates frontend details and toggles section visibility
    admin_headers = _auth(client, "admin_web")
    cur_cfg = client.get("/api/v1/website/admin/settings", headers=admin_headers).json()
    cur_cfg.pop("updated_at", None)
    cur_cfg["phone"] = "+91 98765 43210"
    cur_cfg["hero_title"] = "Fast Freight Across Mumbai, NCR & North India"
    cur_cfg["show_corridors"] = False

    upd = client.put(
        "/api/v1/website/admin/settings",
        headers=admin_headers,
        json=cur_cfg,
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "+91 98765 43210"

    # Public endpoint reflects Admin updates immediately
    pub2 = client.get("/api/v1/website/public").json()
    assert pub2["phone"] == "+91 98765 43210"
    assert pub2["hero_title"] == "Fast Freight Across Mumbai, NCR & North India"
    assert pub2["show_corridors"] is False

    # 5. Admin manages inquiries (list, update status/note, delete)
    inqs = client.get("/api/v1/website/admin/inquiries", headers=admin_headers).json()
    assert len(inqs) == 1
    assert inqs[0]["id"] == inq_id

    patched = client.patch(
        f"/api/v1/website/admin/inquiries/{inq_id}",
        headers=admin_headers,
        json={"status": "QUOTED", "admin_notes": "Quoted Rs 53,000 for 32ft MXL"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "QUOTED"
    assert "53,000" in patched.json()["admin_notes"]

    deleted = client.delete(
        f"/api/v1/website/admin/inquiries/{inq_id}", headers=admin_headers
    )
    assert deleted.status_code == 204
