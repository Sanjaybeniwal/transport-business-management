"""Phase 2 tests: Vehicles, Compliance Alerts, Parties, Routes, and RBAC."""

import os
from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    get_settings.cache_clear()
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in ("users", "vehicles", "drivers", "parties", "routes"):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "ops_test",
                "full_name": "Ops Manager",
                "password_hash": hash_password("Secret123!"),
                "role": "operations",
                "is_active": True,
            },
            {
                "username": "viewer_test2",
                "full_name": "Viewer",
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


def _auth_header(client: TestClient, username: str) -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "Secret123!"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_party_crud_and_type_filter(client: TestClient):
    headers = _auth_header(client, "ops_test")

    r1 = client.post(
        "/api/v1/parties",
        headers=headers,
        json={"name": "SKCM GGN", "party_type": "TRANSPORTER", "default_mamul": 300},
    )
    assert r1.status_code == 201
    p1 = r1.json()
    assert p1["name"] == "SKCM GGN"

    r2 = client.post(
        "/api/v1/parties",
        headers=headers,
        json={"name": "KTS Bombay", "party_type": "OPERATOR", "default_mamul": 1300},
    )
    assert r2.status_code == 201

    r3 = client.post(
        "/api/v1/parties",
        headers=headers,
        json={"name": "BUTS Bombay", "party_type": "BOTH"},
    )
    assert r3.status_code == 201

    # Filtering TRANSPORTER includes BOTH
    transporters = client.get(
        "/api/v1/parties?party_type=TRANSPORTER", headers=headers
    ).json()
    names = {p["name"] for p in transporters}
    assert names == {"SKCM GGN", "BUTS Bombay"}

    # Duplicate party rejected
    dup = client.post(
        "/api/v1/parties",
        headers=headers,
        json={"name": "SKCM GGN", "party_type": "TRANSPORTER"},
    )
    assert dup.status_code == 409


def test_vehicle_crud_and_compliance_alerts(client: TestClient):
    headers = _auth_header(client, "ops_test")
    operators = client.get("/api/v1/parties?party_type=OPERATOR", headers=headers).json()
    kts = next(o for o in operators if o["name"] == "KTS Bombay")

    today = date.today()
    expired_date = (today - timedelta(days=5)).isoformat()
    soon_date = (today + timedelta(days=10)).isoformat()
    safe_date = (today + timedelta(days=120)).isoformat()

    res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "vehicle_no": "mh04 mr 6328",
            "ownership_type": "OWNED_COMMERCIAL",
            "chassis_no": "U7751",
            "engine_no": "36957",
            "monthly_emi": 48264,
            "km_rate": 18,
            "compliance": {
                "insurance_expiry": expired_date,
                "fitness_expiry": soon_date,
                "pucc_expiry": safe_date,
            },
            "service": {"last_service_km": 81600, "last_service_date": "2026-08-01"},
        },
    )
    assert res.status_code == 201
    v = res.json()
    assert v["vehicle_no"] == "MH04MR6328"
    assert v["monthly_emi"] == 48264

    # Market vehicle linked to operator
    res2 = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "vehicle_no": "MH04MR3027",
            "ownership_type": "MARKET",
            "default_operator_id": kts["id"],
        },
    )
    assert res2.status_code == 201
    assert res2.json()["default_operator_name"] == "KTS Bombay"

    alerts = client.get("/api/v1/vehicles/compliance-alerts?days=30", headers=headers).json()
    assert len(alerts) == 2
    assert alerts[0]["severity"] == "EXPIRED"
    assert alerts[0]["document_label"] == "Insurance"
    assert alerts[1]["severity"] == "EXPIRING_SOON"
    assert alerts[1]["document_label"] == "Fitness"


def test_route_crud_and_viewer_rbac(client: TestClient):
    ops_headers = _auth_header(client, "ops_test")
    viewer_headers = _auth_header(client, "viewer_test2")

    # Viewer cannot create route
    denied = client.post(
        "/api/v1/routes",
        headers=viewer_headers,
        json={"origin": "Sohna", "destination": "Kandiwali"},
    )
    assert denied.status_code == 403

    created = client.post(
        "/api/v1/routes",
        headers=ops_headers,
        json={
            "origin": "Sohna",
            "destination": "Kandiwali",
            "reference_party_fair": 29000,
            "reference_operator_fair": 29000,
            "default_hammali": 1500,
        },
    )
    assert created.status_code == 201
    route_id = created.json()["id"]

    # Viewer CAN read routes
    listed = client.get("/api/v1/routes", headers=viewer_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # Update route
    updated = client.patch(
        f"/api/v1/routes/{route_id}",
        headers=ops_headers,
        json={"reference_party_fair": 30000},
    )
    assert updated.status_code == 200
    assert updated.json()["reference_party_fair"] == 30000


def test_driver_crud_and_vehicle_assignment(client: TestClient):
    ops_headers = _auth_header(client, "ops_test")
    viewer_headers = _auth_header(client, "viewer_test2")

    # Viewer cannot create driver
    denied = client.post(
        "/api/v1/drivers",
        headers=viewer_headers,
        json={"name": "Ramesh Kumar"},
    )
    assert denied.status_code == 403

    drv = client.post(
        "/api/v1/drivers",
        headers=ops_headers,
        json={
            "name": "Ramesh Kumar",
            "phone": "9812345678",
            "license_no": "mh0420210001234",
            "license_expiry": "2030-05-01",
            "monthly_salary": 22000,
        },
    )
    assert drv.status_code == 201
    d_body = drv.json()
    d_id = d_body["id"]
    assert d_body["license_no"] == "MH0420210001234"

    # Assign driver to an owned commercial vehicle
    veh = client.post(
        "/api/v1/vehicles",
        headers=ops_headers,
        json={
            "vehicle_no": "MH04DRV999",
            "ownership_type": "OWNED_COMMERCIAL",
            "assigned_driver_id": d_id,
            "monthly_emi": 48264,
        },
    )
    assert veh.status_code == 201
    v_body = veh.json()
    v_id = v_body["id"]
    assert v_body["assigned_driver_id"] == d_id
    assert v_body["assigned_driver_name"] == "Ramesh Kumar"
    assert v_body["assigned_driver_phone"] == "9812345678"
    assert v_body["assigned_driver_license_no"] == "MH0420210001234"

    # Updating driver phone cascades onto assigned vehicle
    upd = client.patch(
        f"/api/v1/drivers/{d_id}",
        headers=ops_headers,
        json={"phone": "9998887776"},
    )
    assert upd.status_code == 200
    v_refetched = client.get(f"/api/v1/vehicles/{v_id}", headers=ops_headers).json()
    assert v_refetched["assigned_driver_phone"] == "9998887776"
