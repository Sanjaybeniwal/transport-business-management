"""Tests for Credit Card Manager: dynamic CRUD, usage/pay tx, 2-day alerts & filtered exports."""

import os
from io import BytesIO
import openpyxl
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.bot_protection import rate_limiter  # noqa: E402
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
        "site_settings",
        "credit_cards",
        "credit_card_months",
        "credit_card_transactions",
    ):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "cc_admin",
                "full_name": "CC Admin",
                "password_hash": hash_password("Secret123!"),
                "role": "admin",
                "is_active": True,
            },
            {
                "username": "cc_ops",
                "full_name": "CC Ops",
                "password_hash": hash_password("Secret123!"),
                "role": "operations",
                "is_active": True,
            },
        ]
    )
    rate_limiter.reset()
    yield
    rate_limiter.reset()
    sync_client.drop_database(settings.DATABASE_NAME)
    sync_client.close()


def _login(client: TestClient, username: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_dynamic_empty_start_search_and_2_day_alerts():
    with TestClient(app) as client:
        headers = _login(client, "cc_admin", "Secret123!")

        # Starts empty with zero static cards in code
        empty_board = client.get("/api/v1/credit-cards?billing_month=2026-12", headers=headers)
        assert empty_board.status_code == 200
        assert empty_board.json()["summary"]["card_count"] == 0

        # Add two dynamic cards for testing alerts & search
        c1 = client.post(
            "/api/v1/credit-cards?billing_month=2026-11&initial_bill_amount=69022&initial_use_value=50",
            headers=headers,
            json={
                "card_label": "TESTBANK2211",
                "bank_name": "TestBank",
                "last4": "2211",
                "holder_name": "Test Holder",
                "bill_day": 22,
                "pay_day": 11,
            },
        ).json()
        c2 = client.post(
            "/api/v1/credit-cards?billing_month=2026-11&initial_bill_amount=50000&initial_use_value=20",
            headers=headers,
            json={
                "card_label": "MONTHEND1201",
                "bank_name": "DemoBank",
                "last4": "1201",
                "holder_name": "Test Holder",
                "bill_day": 12,
                "pay_day": 1,
            },
        ).json()
        assert c1["cycle_code"] == "B-22-P-11"
        assert c2["cycle_code"] == "B-12-P-01"

        # Mark MONTHEND1201 paid in 2026-11; verify search & summary totals
        client.put(
            f"/api/v1/credit-cards/{c2['id']}/month",
            headers=headers,
            json={"billing_month": "2026-11", "is_paid": True},
        )
        board = client.get("/api/v1/credit-cards?billing_month=2026-11", headers=headers).json()
        assert board["summary"]["card_count"] == 2
        assert board["summary"]["total_bill_amount"] == 119022.0
        assert board["summary"]["total_paid_amount"] == 50000.0
        assert board["summary"]["total_balance_due"] == 69022.0
        assert board["summary"]["total_use_value"] == 70.0

        # Search by bank
        filt = client.get("/api/v1/credit-cards?billing_month=2026-11&search=TestBank", headers=headers).json()
        assert len(filt["items"]) == 1
        assert filt["items"][0]["card_label"] == "TESTBANK2211"

        # 2-Day Before Alert for BILL_DATE (2026-12-20 -> 22 Dec = 2d)
        al_bill = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-20", headers=headers).json()
        bill_map = {a["card_label"]: a for a in al_bill if a["alert_type"] == "BILL_DATE"}
        assert "TESTBANK2211" in bill_map
        assert bill_map["TESTBANK2211"]["days_remaining"] == 2
        assert bill_map["TESTBANK2211"]["bill_amount"] == 69022.0

        # On 2026-12-19 (3 days before), TESTBANK2211 bill_day=22 must NOT fire 2-day alert
        al_prev = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-19", headers=headers).json()
        assert not any(a["card_label"] == "TESTBANK2211" and a["alert_type"] == "BILL_DATE" for a in al_prev)

        # Month-end rollover Pay Date alert: 2026-12-30 -> pay_day=1 (2027-01-01 = 2d)
        al_pay = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-30", headers=headers).json()
        pay_map = {a["card_label"]: a for a in al_pay if a["alert_type"] == "PAY_DATE"}
        assert "MONTHEND1201" in pay_map
        assert pay_map["MONTHEND1201"]["target_date"] == "2027-01-01"
        assert pay_map["MONTHEND1201"]["days_remaining"] == 2


def test_admin_card_crud_usage_tx_and_filtered_exports():
    with TestClient(app) as client:
        admin_hdr = _login(client, "cc_admin", "Secret123!")
        ops_hdr = _login(client, "cc_ops", "Secret123!")

        # Non-admin blocked from creating/modifying cards
        forbidden = client.post(
            "/api/v1/credit-cards",
            headers=ops_hdr,
            json={"card_label": "SAMPLE1111", "bank_name": "Sample", "last4": "1111", "holder_name": "Ops", "bill_day": 10, "pay_day": 25},
        )
        assert forbidden.status_code == 403

        # Create a card in Dec-26 with initial bill & use
        c = client.post(
            "/api/v1/credit-cards?billing_month=2026-12&initial_bill_amount=10000&initial_use_value=10",
            headers=admin_hdr,
            json={
                "card_label": "CARD8899",
                "bank_name": "TestBank",
                "last4": "8899",
                "holder_name": "Admin User",
                "bill_day": 23,
                "pay_day": 10,
                "is_flagged": False,
            },
        )
        assert c.status_code == 201, c.text
        card_id = c.json()["id"]
        assert c.json()["cycle_code"] == "B-23-P-10"

        # Log USE transaction (+15,000 bill, +15 use)
        tx1 = client.post(
            f"/api/v1/credit-cards/{card_id}/transactions",
            headers=admin_hdr,
            json={
                "billing_month": "2026-12",
                "tx_date": "2026-12-21",
                "tx_type": "USE",
                "amount": 15000,
                "use_units": 15,
                "description": "Diesel card swap",
            },
        )
        assert tx1.status_code == 201, tx1.text

        # Log PAYMENT transaction (25,000 -> marks PAID)
        tx2 = client.post(
            f"/api/v1/credit-cards/{card_id}/transactions",
            headers=admin_hdr,
            json={
                "billing_month": "2026-12",
                "tx_date": "2026-12-21",
                "tx_type": "PAYMENT",
                "amount": 25000,
                "use_units": 0,
                "description": "NEFT Bill Pay",
            },
        )
        assert tx2.status_code == 201

        dec_board = client.get(
            "/api/v1/credit-cards?billing_month=2026-12&search=CARD8899", headers=admin_hdr
        ).json()
        assert len(dec_board["items"]) == 1
        item = dec_board["items"][0]
        assert item["bill_amount"] == 25000.0
        assert item["paid_amount"] == 25000.0
        assert item["balance_due"] == 0.0
        assert item["use_value"] == 25.0
        assert item["is_paid"] is True

        # Filtered Excel & PDF export for Credit Cards
        xlsx_r = client.get(
            "/api/v1/reports/manager-export?module=credit_cards&format=excel&billing_month=2026-12&search=CARD8899",
            headers=admin_hdr,
        )
        assert xlsx_r.status_code == 200
        assert xlsx_r.content[:2] == b"PK"
        wb = openpyxl.load_workbook(BytesIO(xlsx_r.content), data_only=True)
        flat = " ".join(str(v) for row in wb.active.iter_rows(values_only=True) for v in row if v is not None)
        assert "CARD8899" in flat
        assert "TESTBANK2211" not in flat

        pdf_r = client.get(
            "/api/v1/reports/manager-export?module=credit_cards&format=pdf&billing_month=2026-12&search=CARD8899",
            headers=admin_hdr,
        )
        assert pdf_r.status_code == 200
        assert pdf_r.content[:4] == b"%PDF"

        # Clean up tx deletion & card deletion
        del_tx = client.delete(f"/api/v1/credit-cards/transactions/{tx1.json()['id']}", headers=admin_hdr)
        assert del_tx.status_code == 204
        del_card = client.delete(f"/api/v1/credit-cards/{card_id}", headers=admin_hdr)
        assert del_card.status_code == 204
