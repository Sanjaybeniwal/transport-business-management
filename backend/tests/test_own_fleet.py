"""Phase 4 tests: Own-Vehicle Trips, Round-Trip Cycles, Expenses, Baselines & Vehicle P&L."""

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
        "vehicle_expenses",
        "vehicle_fy_baselines",
    ):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "ops_own",
                "full_name": "Fleet Manager",
                "password_hash": hash_password("Secret123!"),
                "role": "operations",
                "is_active": True,
            },
            {
                "username": "acct_own",
                "full_name": "Accounts Manager",
                "password_hash": hash_password("Secret123!"),
                "role": "accounts",
                "is_active": True,
            },
            {
                "username": "viewer_own",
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


def _auth(client: TestClient, username: str) -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": "Secret123!"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_own_trips_cycles_expenses_and_pnl(client: TestClient):
    headers = _auth(client, "ops_own")
    acct_headers = _auth(client, "acct_own")
    viewer_headers = _auth(client, "viewer_own")

    # Register owned vehicle MH04MR6328 with EMI 48264 and KM rate 18
    v_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "ownership_type": "OWNED_COMMERCIAL",
            "monthly_emi": 48264,
            "km_rate": 18,
        },
    )
    assert v_res.status_code == 201

    # Trip 1: Fair 38000, Comi 1300, Adv 36700 -> Bal 0, Trip P&L 36700
    t1_res = client.post(
        "/api/v1/own-fleet/trips",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "s_no": 53,
            "trip_date": "2026-10-13",
            "from_location": "Dhuri",
            "to_location": "Bhiwandi",
            "transporter_name": "Baba Jasnath Bombay",
            "fair": 38000,
            "comi_ext": 1300,
            "advance": 36700,
            "adv_pay_date": "2026-10-17",
        },
    )
    assert t1_res.status_code == 201
    t1 = t1_res.json()
    assert t1["balance"] == 0
    assert t1["trip_profit_loss"] == 36700

    # Trip 2: Fair 58000, Comi 2000, Adv 53000 -> Bal 3000, Dr Adv 27450 (3 tranches), Toll 5000
    # Trip P&L = 58000 - 2000 - 27450 - 5000 = 23550
    t2_res = client.post(
        "/api/v1/own-fleet/trips",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "trip_date": "2026-10-21",
            "from_location": "Goregaonv",
            "to_location": "Roorki",
            "transporter_name": "Naresh Uttranchal Bombay",
            "fair": 58000,
            "comi_ext": 2000,
            "advance": 53000,
            "dr_advance_tranches": [
                {"amount": 5000},
                {"amount": 12450},
                {"amount": 10000},
            ],
            "uria": 0,
            "toll_ext": 5000,
        },
    )
    assert t2_res.status_code == 201
    t2 = t2_res.json()
    assert t2["s_no"] == 54
    assert t2["balance"] == 3000
    assert t2["dr_advance_total"] == 27450
    assert t2["trip_profit_loss"] == 23550

    # Append 1000 Dr Advance to Trip 2 -> Dr Adv 28450, Trip P&L 22550
    dr_res = client.post(
        f"/api/v1/own-fleet/trips/{t2['id']}/dr-advances",
        headers=headers,
        json={"amount": 1000, "notes": "Extra route cash"},
    )
    assert dr_res.status_code == 200
    assert dr_res.json()["dr_advance_total"] == 28450
    assert dr_res.json()["trip_profit_loss"] == 22550

    # Group Trip 1 & Trip 2 into Round-Trip Cycle 15=95
    # Start 97865, End 101567 -> Total KM 3702, KM* = 66636
    # Driver +/- = 66636 - 53060 + 6615 = 20191
    c_res = client.post(
        "/api/v1/own-fleet/cycles",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "cycle_label": "15=95",
            "trip_ids": [t1["id"], t2["id"]],
            "start_km": 97865,
            "end_km": 101567,
            "diesel_deduction": 53060,
            "adjustment_amount": 6615,
            "settlement_note": "19000 pay at 28/10/26",
        },
    )
    assert c_res.status_code == 201
    cycle = c_res.json()
    assert cycle["total_km"] == 3702
    assert cycle["km_amount"] == 66636
    assert cycle["driver_settlement_amount"] == 20191
    assert cycle["trip_s_nos"] == [53, 54]

    # Record EMI (48264) & Insurance overhead (49000) separately
    e1 = client.post(
        "/api/v1/own-fleet/expenses",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "expense_date": "2026-10-13",
            "category": "EMI",
            "description": "Oct EMI",
            "amount": 48264,
        },
    )
    assert e1.status_code == 201

    e2 = client.post(
        "/api/v1/own-fleet/expenses",
        headers=headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "expense_date": "2026-10-21",
            "category": "INSURANCE",
            "description": "Annual Insurance",
            "amount": 49000,
        },
    )
    assert e2.status_code == 201

    # Viewer blocked from creating expenses
    denied = client.post(
        "/api/v1/own-fleet/expenses",
        headers=viewer_headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2026-27",
            "expense_date": "2026-10-21",
            "category": "GPS",
            "description": "GPS",
            "amount": 1000,
        },
    )
    assert denied.status_code == 403

    # Upsert 2025-26 baseline from P&L3628 (accounts/admin only)
    b_res = client.put(
        "/api/v1/own-fleet/baselines",
        headers=acct_headers,
        json={
            "vehicle_no": "MH04MR6328",
            "financial_year": "2025-26",
            "fair_total": 1157500,
            "comi_ext_total": 24250,
            "advance_total": 1089250,
            "balance_total": 44000,
            "dr_advance_total": 744650,
            "uria_total": 17770,
            "toll_ext_total": 40950,
            "emi_total": 241320,
            "emi_count": 5,
            "driver_plus_minus_total": 50749,
            "overheads_total": 0,
        },
    )
    assert b_res.status_code == 200
    assert b_res.json()["net_profit_loss"] == 37811

    # Verify Vehicle P&L for 2026-27 and Till Today
    pnl = client.get(
        "/api/v1/own-fleet/pnl?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=headers,
    ).json()
    fy26 = pnl["selected_fy"]
    # Trip P&L: 36700 + 22550 = 59250
    # Net P&L: 59250 - 48264 (EMI) - 20191 (Driver +/-) - 49000 (Insurance) = -58205
    assert fy26["trip_profit_loss_total"] == 59250
    assert fy26["emi_total"] == 48264
    assert fy26["emi_count"] == 1
    assert fy26["driver_plus_minus_total"] == 20191
    assert fy26["overheads_total"] == 49000
    assert fy26["net_profit_loss"] == -58205

    till = pnl["till_today"]
    assert till["emi_count"] == 6  # 5 baseline + 1 live
    assert till["net_profit_loss"] == round(37811 - 58205, 2)

    # Create a driver and assign to MH04MR6328, then fetch Monthly & Trip-Based Driver Report
    drv_res = client.post(
        "/api/v1/drivers",
        headers=headers,
        json={"name": "Raju Driver", "phone": "+91 98100 00001", "monthly_salary": 22000},
    )
    assert drv_res.status_code == 201
    drv_id = drv_res.json()["id"]
    upd_v = client.patch(
        f"/api/v1/vehicles/{v_res.json()['id']}",
        headers=headers,
        json={"assigned_driver_id": drv_id},
    )
    assert upd_v.status_code == 200

    dr_rep = client.get(
        f"/api/v1/own-fleet/driver-report?financial_year=2026-27&driver_id={drv_id}",
        headers=headers,
    )
    assert dr_rep.status_code == 200
    body = dr_rep.json()
    assert body["summary"]["trip_count"] == 2
    assert body["summary"]["cycle_count"] == 1
    assert body["summary"]["driver_settlement_total"] == 20191
    assert len(body["monthly_rows"]) == 1
    m_row = body["monthly_rows"][0]
    assert m_row["month"] == "2026-10"
    assert m_row["driver_name"] == "Raju Driver"
    assert m_row["monthly_salary"] == 22000
    assert m_row["driver_settlement_amount"] == 20191

    # Trip-based view orders newest trip first (#54 then #53) and attaches settlement to closing trip #54 only
    assert [t["s_no"] for t in body["trip_rows"]] == [54, 53]
    assert body["trip_rows"][0]["cycle_driver_settlement"] == 20191
    assert body["trip_rows"][1]["cycle_driver_settlement"] is None

    # Filter by specific month + download PDF (monthly/trip) & Excel
    by_m = client.get(
        "/api/v1/own-fleet/driver-report?financial_year=2026-27&month=2026-10",
        headers=headers,
    )
    assert by_m.status_code == 200
    assert by_m.json()["summary"]["trip_count"] == 2

    assert client.get(
        "/api/v1/reports/pdf/driver-report?mode=monthly&financial_year=2026-27",
        headers=headers,
    ).content.startswith(b"%PDF-")
    assert client.get(
        "/api/v1/reports/pdf/driver-report?mode=trip&financial_year=2026-27",
        headers=headers,
    ).content.startswith(b"%PDF-")
    xl = client.get(
        "/api/v1/reports/excel/driver-report?financial_year=2026-27",
        headers=headers,
    )
    assert xl.status_code == 200
    assert "spreadsheetml" in xl.headers["content-type"]
