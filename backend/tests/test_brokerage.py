"""Phase 3 tests: Brokerage trips (#OP/$SP), multi-tranche advances, POD, batch settlements & margin."""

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
    for col in ("users", "brokerage_trips", "settlement_batches", "parties"):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "acct_test",
                "full_name": "Accounts Exec",
                "password_hash": hash_password("Secret123!"),
                "role": "accounts",
                "is_active": True,
            },
            {
                "username": "viewer_test3",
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


def test_create_brokerage_trip_calculations_and_margin(client: TestClient):
    headers = _auth(client, "acct_test")

    # Party Fair 38,000 - Mamul 300 - Adv 33,700 = Bal 4,000 (+ Hammali 0 = 4,000)
    # Op Fair 36,000 - Mamul 1,300 - Adv (5,000 + 17,000 + 4,700 = 26,700) = Bal 8,000
    # Margin = (38,000 - 300) - (36,000 - 1,300) = 37,700 - 34,700 = 3,000
    res = client.post(
        "/api/v1/brokerage-trips",
        headers=headers,
        json={
            "financial_year": "2026-27",
            "trip_date": "2026-05-05",
            "vehicle_no": "HR57A0956",
            "from_location": "Selaquie",
            "to_location": "Bhiwandi",
            "transporter_name": "Jaiveer sharma GGN",
            "operator_name": "BUTS Bombay",
            "party_billing": {
                "fair": 38000,
                "mamul": 300,
                "advance_tranches": [
                    {"amount": 33700, "pay_date": "2026-05-08", "mode": "BANK"}
                ],
                "hammali_tds": 1500,
                "pod_status": "Pending",
            },
            "operator_payable": {
                "fair": 36000,
                "mamul": 1300,
                "advance_tranches": [
                    {"amount": 5000, "pay_date": "2026-05-05", "mode": "CASH"},
                    {"amount": 17000, "pay_date": "2026-05-06", "mode": "BANK"},
                    {"amount": 4700, "pay_date": "2026-05-07", "mode": "UPI"},
                ],
                "pod_status": "Pending",
            },
        },
    )
    assert res.status_code == 201
    trip = res.json()
    assert trip["s_no"] == 1
    assert trip["party_billing"]["balance"] == 4000
    assert trip["party_billing"]["net_amount"] == 5500
    assert trip["party_billing"]["gap"] == 5500
    assert trip["operator_payable"]["advance_total"] == 26700
    assert trip["operator_payable"]["balance"] == 8000
    assert trip["margin"]["freight_diff"] == 2000
    assert trip["margin"]["mamul_diff"] == 1000
    assert trip["margin"]["gross_margin"] == 3000


def test_add_advance_tranche_and_pod_update(client: TestClient):
    headers = _auth(client, "acct_test")
    trips = client.get("/api/v1/brokerage-trips", headers=headers).json()["items"]
    tid = trips[0]["id"]

    # Append ₹2,000 advance on OPERATOR side -> adv=28,700, bal=6,000, gap=6,000
    adv_res = client.post(
        f"/api/v1/brokerage-trips/{tid}/advances",
        headers=headers,
        json={
            "side": "OPERATOR",
            "amount": 2000,
            "pay_date": "2026-05-09",
            "mode": "DIESEL_PUMP",
            "notes": "Pump diesel adjustment",
        },
    )
    assert adv_res.status_code == 200
    op_side = adv_res.json()["operator_payable"]
    assert op_side["advance_total"] == 28700
    assert op_side["balance"] == 6000
    assert op_side["gap"] == 6000
    assert op_side["adv_pay_date"] == "2026-05-09"

    # Update PARTY POD only; OPERATOR POD stays Pending
    pod_res = client.patch(
        f"/api/v1/brokerage-trips/{tid}/pod",
        headers=headers,
        json={"side": "PARTY", "pod_status": "Submitted", "pod_date": "2026-05-15"},
    )
    assert pod_res.status_code == 200
    assert pod_res.json()["party_billing"]["pod_status"] == "Submitted"
    assert pod_res.json()["party_billing"]["pod_date"] == "2026-05-15"
    assert pod_res.json()["operator_payable"]["pod_status"] == "Pending"


def test_batch_settlement_and_summary_totals(client: TestClient):
    headers = _auth(client, "acct_test")
    viewer_headers = _auth(client, "viewer_test3")

    # Create a second trip
    r2 = client.post(
        "/api/v1/brokerage-trips",
        headers=headers,
        json={
            "financial_year": "2026-27",
            "trip_date": "2026-05-10",
            "vehicle_no": "MH04MR3027",
            "from_location": "Sohna",
            "to_location": "Kandiwali",
            "transporter_name": "SKCM GGN",
            "operator_name": "KTS Bombay",
            "party_billing": {
                "fair": 28000,
                "mamul": 300,
                "advance_tranches": [{"amount": 25700, "pay_date": "2026-05-11"}],
                "hammali_tds": 1500,
            },
            "operator_payable": {
                "fair": 28000,
                "mamul": 1300,
                "advance_tranches": [{"amount": 20000, "pay_date": "2026-05-10"}],
            },
        },
    )
    assert r2.status_code == 201
    t2 = r2.json()
    assert t2["s_no"] == 2
    assert t2["party_billing"]["net_amount"] == 3500  # 28000 - 300 - 25700 + 1500

    # Settle both trips on PARTY_RECEIVABLE: Trip 1 (5500) + Trip 2 (3500) = 9000 expected; pay 8500 -> 500 gap
    all_trips = client.get("/api/v1/brokerage-trips", headers=headers).json()["items"]
    trip_ids = [t["id"] for t in all_trips]

    denied = client.post(
        "/api/v1/settlement-batches",
        headers=viewer_headers,
        json={
            "side": "PARTY_RECEIVABLE",
            "settlement_date": "2026-06-29",
            "total_paid_received": 8500,
            "trip_ids": trip_ids,
        },
    )
    assert denied.status_code == 403

    batch_res = client.post(
        "/api/v1/settlement-batches",
        headers=headers,
        json={
            "side": "PARTY_RECEIVABLE",
            "settlement_date": "2026-06-29",
            "total_paid_received": 8500,
            "trip_ids": trip_ids,
            "notes": "8500 RcD / 500 Bal",
        },
    )
    assert batch_res.status_code == 201
    batch = batch_res.json()
    assert batch["total_expected"] == 9000
    assert batch["total_paid_received"] == 8500
    assert batch["gap"] == 500

    # Also test full settlement on OPERATOR_PAYABLE for Trip 2 (6700)
    op_batch = client.post(
        "/api/v1/settlement-batches",
        headers=headers,
        json={
            "side": "OPERATOR_PAYABLE",
            "settlement_date": "2026-06-30",
            "total_paid_received": 6700,
            "trip_ids": [t2["id"]],
            "remarks": "Nil",
        },
    )
    assert op_batch.status_code == 201
    assert op_batch.json()["gap"] == 0

    summary_res = client.get("/api/v1/brokerage-trips", headers=headers).json()
    s = summary_res["summary"]
    assert s["trip_count"] == 2
    assert s["party"]["net_amount"] == 9000
    assert s["party"]["bal_pay"] == 8500
    assert s["party"]["gap"] == 500
    assert s["operator"]["bal_pay"] == 6700
    assert s["operator"]["gap"] == 6000  # Trip 1 still has 6000 operator gap
    assert s["gross_margin"] == 4000  # Trip 1 (3000) + Trip 2 (1000)
