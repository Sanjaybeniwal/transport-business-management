"""Phase 5 tests: Fuel Pump Ledger, #OP Diesel Advance Links, and Self Vehicle Balance."""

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
        "fuel_pumps",
        "fuel_transactions",
        "brokerage_trips",
        "self_vehicle_balances",
    ):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "acct_p5",
                "full_name": "Accounts",
                "password_hash": hash_password("Secret123!"),
                "role": "accounts",
                "is_active": True,
            },
            {
                "username": "viewer_p5",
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


def test_pump_ledger_and_brokerage_op_diesel_link(client: TestClient):
    headers = _auth(client, "acct_p5")

    # Create Hamsafer Indian Oil Pump with ₹10,000 opening balance
    p_res = client.post(
        "/api/v1/fuel-pumps",
        headers=headers,
        json={"name": "Hamsafer Indian Oil Pump", "opening_balance": 10000},
    )
    assert p_res.status_code == 201
    pump_id = p_res.json()["id"]

    # Create a brokerage trip for MH04LY6544 (Op Fair 32,000, Mamul 1,400, Adv 0 -> Bal 30,600)
    trip_res = client.post(
        "/api/v1/brokerage-trips",
        headers=headers,
        json={
            "financial_year": "2026-27",
            "trip_date": "2026-12-09",
            "vehicle_no": "MH04LY6544",
            "from_location": "Faridabad",
            "to_location": "Bhiwandi",
            "transporter_name": "SKCM GGN",
            "operator_name": "KTS Bombay",
            "party_billing": {"fair": 32000, "mamul": 400},
            "operator_payable": {"fair": 32000, "mamul": 1400},
        },
    )
    assert trip_res.status_code == 201
    trip_id = trip_res.json()["id"]

    # 12/6 Cred Pay 50,000 -> Running Bal = 10,000 + 50,000 = 60,000
    tx1 = client.post(
        f"/api/v1/fuel-pumps/{pump_id}/transactions",
        headers=headers,
        json={
            "tx_date": "2026-12-06",
            "tx_type": "CREDIT_PAYMENT",
            "credit_amount": 50000,
        },
    )
    assert tx1.status_code == 201
    assert tx1.json()["running_balance"] == 60000

    # 12/9 Diesel Fill 200L / ₹19,046 linked to #OP trip -> Running Bal = 40,954
    tx2 = client.post(
        f"/api/v1/fuel-pumps/{pump_id}/transactions",
        headers=headers,
        json={
            "tx_date": "2026-12-09",
            "tx_type": "DIESEL_FILL",
            "vehicle_no": "MH04LY6544",
            "quantity_liters": 200,
            "diesel_amount": 19046,
            "linked_brokerage_trip_id": trip_id,
        },
    )
    assert tx2.status_code == 201
    tx2_id = tx2.json()["id"]
    assert tx2.json()["running_balance"] == 40954

    # Verify #OP advance tranche was automatically added (32000 - 1400 - 19046 = 11554)
    trip_after = client.get(f"/api/v1/brokerage-trips/{trip_id}", headers=headers).json()
    assert trip_after["operator_payable"]["advance_total"] == 19046
    assert trip_after["operator_payable"]["balance"] == 11554
    assert trip_after["operator_payable"]["advance_tranches"][0]["mode"] == "DIESEL_PUMP"

    # Deleting linked diesel tx restores pump balance & removes #OP tranche
    del_res = client.delete(
        f"/api/v1/fuel-pumps/transactions/{tx2_id}", headers=headers
    )
    assert del_res.status_code == 204
    ledger = client.get(
        f"/api/v1/fuel-pumps/{pump_id}/transactions", headers=headers
    ).json()
    assert ledger["summary"]["closing_balance"] == 60000

    trip_restored = client.get(
        f"/api/v1/brokerage-trips/{trip_id}", headers=headers
    ).json()
    assert trip_restored["operator_payable"]["advance_total"] == 0
    assert trip_restored["operator_payable"]["balance"] == 30600


def test_self_vehicle_balance_recovery_and_totals(client: TestClient):
    headers = _auth(client, "acct_p5")
    viewer_headers = _auth(client, "viewer_p5")

    # Viewer blocked from creating
    denied = client.post(
        "/api/v1/self-balances",
        headers=viewer_headers,
        json={
            "trip_date": "2025-07-02",
            "vehicle_no": "NL01AC9588",
            "from_location": "Jaipur",
            "to_location": "Bombay",
            "transporter_name": "Raja Tempo",
            "fair": 25000,
        },
    )
    assert denied.status_code == 403

    r1 = client.post(
        "/api/v1/self-balances",
        headers=headers,
        json={
            "trip_date": "2025-07-02",
            "vehicle_no": "NL01AC9588",
            "from_location": "Jaipur",
            "to_location": "Bombay",
            "transporter_name": "Raja Tempo",
            "fair": 25000,
            "comi_ext": 200,
            "advance": 22800,
        },
    ).json()
    assert r1["balance"] == 2000
    assert r1["difference"] == 2000
    assert r1["is_settled"] is False

    r2 = client.post(
        "/api/v1/self-balances",
        headers=headers,
        json={
            "trip_date": "2026-01-06",
            "vehicle_no": "MH04MR6328",
            "from_location": "Jammu",
            "to_location": "Nawashiwa",
            "transporter_name": "Rohtash Bhanja",
            "fair": 44000,
            "comi_ext": 200,
            "advance": 39800,
        },
    ).json()

    # Receive 2500 with Cammistion mark_settled=True (1500 remaining difference, marked settled)
    rec = client.post(
        f"/api/v1/self-balances/{r2['id']}/receive",
        headers=headers,
        json={
            "amount_received": 2500,
            "receipt_date": "2026-06-11",
            "remarks": "Cammistion",
            "mark_settled": True,
        },
    ).json()
    assert rec["balance_rcd"] == 2500
    assert rec["difference"] == 1500
    assert rec["is_settled"] is True

    # Summary includes ALL rows (fixing Excel's J4:J50 & hidden-row SUBTOTAL bug)
    open_list = client.get(
        "/api/v1/self-balances?status_filter=OPEN", headers=headers
    ).json()
    assert len(open_list["items"]) == 1
    assert open_list["items"][0]["vehicle_no"] == "NL01AC9588"
    assert open_list["summary"]["total_balance"] == 6000
    assert open_list["summary"]["total_received"] == 2500
    assert open_list["summary"]["total_difference"] == 3500
    assert open_list["summary"]["open_difference"] == 2000
