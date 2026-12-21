"""Tests for Profile Section & Effective-Dated KM Fair Charge (future-only policy)."""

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
    get_settings.cache_clear()
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in (
        "users",
        "vehicles",
        "own_vehicle_trips",
        "round_trip_cycles",
        "km_rate_rules",
    ):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "admin_prof",
                "full_name": "Profile Admin",
                "password_hash": hash_password("Secret123!"),
                "role": "admin",
                "is_active": True,
            },
            {
                "username": "ops_prof",
                "full_name": "Ops Staff",
                "password_hash": hash_password("Secret123!"),
                "role": "operations",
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


def _auth(client: TestClient, username: str) -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "Secret123!"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_profile_and_effective_dated_km_rate_preserves_old_data(client: TestClient):
    admin_hdr = _auth(client, "admin_prof")
    ops_hdr = _auth(client, "ops_prof")

    # 1. Seed vehicle + historical trip & cycle on 2026-10-15 at ₹18/km
    v_res = client.post(
        "/api/v1/vehicles",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "ownership_type": "OWNED_COMMERCIAL",
            "monthly_emi": 48264,
            "km_rate": 18,
        },
    )
    assert v_res.status_code == 201

    t_old = client.post(
        "/api/v1/own-fleet/trips",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "s_no": 1,
            "trip_date": "2026-10-15",
            "from_location": "Bhiwandi",
            "to_location": "Ludhiana",
            "transporter_name": "SKCM",
            "fair": 50000,
        },
    ).json()

    c_old = client.post(
        "/api/v1/own-fleet/cycles",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "cycle_label": "1=old",
            "trip_ids": [t_old["id"]],
            "start_km": 10000,
            "end_km": 11000,
            "diesel_deduction": 10000,
            "adjustment_amount": 0,
        },
    ).json()
    assert c_old["km_rate"] == 18.0
    assert c_old["km_amount"] == 18000.0

    # 2. Non-admin cannot update KM rate
    denied = client.post(
        "/api/v1/profile/km-rate",
        headers=ops_hdr,
        json={"km_rate": 22.0, "effective_from": "2026-12-21", "vehicle_no": "ALL"},
    )
    assert denied.status_code == 403

    # 3. Admin sets ₹20/km from 2026-12-21 and schedules ₹21.5/km from 2027-01-01
    r1 = client.post(
        "/api/v1/profile/km-rate",
        headers=admin_hdr,
        json={
            "km_rate": 20.0,
            "effective_from": "2026-12-21",
            "vehicle_no": "ALL",
            "notes": "Dec hike",
        },
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/profile/km-rate",
        headers=admin_hdr,
        json={
            "km_rate": 21.5,
            "effective_from": "2027-01-01",
            "vehicle_no": "ALL",
            "notes": "New year hike",
        },
    )
    assert r2.status_code == 201

    # 4. Old cycle on 2026-10-15 MUST remain untouched at ₹18/km (₹18,000)
    cycles_after = client.get(
        "/api/v1/own-fleet/cycles?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=admin_hdr,
    ).json()
    old_cycle_after = next(c for c in cycles_after if c["id"] == c_old["id"])
    assert old_cycle_after["km_rate"] == 18.0
    assert old_cycle_after["km_amount"] == 18000.0

    # 5. A backdated trip/cycle on 2026-11-10 (< 2026-12-21) STILL resolves ₹18/km
    t_mid = client.post(
        "/api/v1/own-fleet/trips",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "s_no": 2,
            "trip_date": "2026-11-10",
            "from_location": "Vapi",
            "to_location": "Ambala",
            "transporter_name": "Vinod",
            "fair": 40000,
        },
    ).json()
    c_mid = client.post(
        "/api/v1/own-fleet/cycles",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "cycle_label": "2=pre",
            "trip_ids": [t_mid["id"]],
            "start_km": 11000,
            "end_km": 12000,
        },
    ).json()
    assert c_mid["km_rate"] == 18.0
    assert c_mid["km_amount"] == 18000.0

    # 6. A cycle on 2026-12-22 (>= 2026-12-21, < 2027-01-01) picks ₹20/km
    t_new = client.post(
        "/api/v1/own-fleet/trips",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "s_no": 3,
            "trip_date": "2026-12-22",
            "from_location": "Mumbai",
            "to_location": "Gurgaon",
            "transporter_name": "SKCM",
            "fair": 50000,
        },
    ).json()
    c_new = client.post(
        "/api/v1/own-fleet/cycles",
        headers=admin_hdr,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "cycle_label": "3=post",
            "trip_ids": [t_new["id"]],
            "start_km": 12000,
            "end_km": 13000,
        },
    ).json()
    assert c_new["km_rate"] == 20.0
    assert c_new["km_amount"] == 20000.0

    # 7. Future effective lookup resolves ₹21.5/km on 2027-01-05
    eff_fut = client.get(
        "/api/v1/profile/km-rate/effective?vehicle_no=MH04MR6328&as_of_date=2027-01-05",
        headers=admin_hdr,
    ).json()
    assert eff_fut["km_rate"] == 21.5

    # 8. Update own profile full_name & inspect profile overview
    prof_upd = client.patch(
        "/api/v1/profile/me",
        headers=admin_hdr,
        json={"full_name": "Sanjay Beniwal"},
    )
    assert prof_upd.status_code == 200
    assert prof_upd.json()["full_name"] == "Sanjay Beniwal"
