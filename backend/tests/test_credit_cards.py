"""Tests for Credit Card Manager: screenshot seed, usage/pay CRUD, 2-day alerts & filtered exports."""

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


def test_screenshot_seed_search_and_2_day_alerts():
    with TestClient(app) as client:
        headers = _login(client, "cc_admin", "Secret123!")

        # Initial load auto-seeds all 15 cards & Nov-26 snapshot from screenshot
        board = client.get("/api/v1/credit-cards?billing_month=2026-11", headers=headers)
        assert board.status_code == 200, board.text
        data = board.json()
        assert data["summary"]["card_count"] == 15
        assert data["summary"]["total_bill_amount"] == 416778.0
        assert data["summary"]["total_use_value"] == 215.0
        assert data["summary"]["total_paid_amount"] == 315279.0
        assert data["summary"]["total_balance_due"] == 101499.0

        # Search by bank/cycle
        rbl = client.get("/api/v1/credit-cards?billing_month=2026-11&search=RBL", headers=headers).json()
        assert len(rbl["items"]) == 2
        assert rbl["items"][0]["cycle_code"] == "B-22-P-11"

        # 2-Day Before Alert for BILL_DATE (2026-12-20 -> 22 Dec RBL7237. / RBL6965 = 2d!)
        al_bill = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-20", headers=headers).json()
        bill_labels = {a["card_label"] for a in al_bill if a["alert_type"] == "BILL_DATE"}
        assert {"RBL7237.", "RBL6965"}.issubset(bill_labels)
        rbl_bill = next(a for a in al_bill if a["card_label"] == "RBL7237." and a["alert_type"] == "BILL_DATE")
        assert rbl_bill["days_remaining"] == 2

        # On 2026-12-19 (3 days before), RBL7237. bill_day=22 must NOT fire 2-day alert
        al_prev = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-19", headers=headers).json()
        assert not any(a["card_label"] == "RBL7237." and a["alert_type"] == "BILL_DATE" for a in al_prev)

        # Month-end rollover Pay Date alert: 2026-12-30 -> pay_day=1 (HDFC3955 Pay Date 2027-01-01 = 2d)
        al_pay = client.get("/api/v1/credit-cards/alerts?days=2&as_of_date=2026-12-30", headers=headers).json()
        pay_map = {a["card_label"]: a for a in al_pay if a["alert_type"] == "PAY_DATE"}
        assert "HDFC3955" in pay_map
        assert pay_map["HDFC3955"]["target_date"] == "2027-01-01"
        assert pay_map["HDFC3955"]["days_remaining"] == 2


def test_admin_card_crud_usage_tx_and_filtered_exports():
    with TestClient(app) as client:
        admin_hdr = _login(client, "cc_admin", "Secret123!")
        ops_hdr = _login(client, "cc_ops", "Secret123!")

        # Non-admin blocked from creating/modifying cards
        forbidden = client.post(
            "/api/v1/credit-cards",
            headers=ops_hdr,
            json={"card_label": "KOTAK1111", "bank_name": "Kotak", "last4": "1111", "bill_day": 10, "pay_day": 25},
        )
        assert forbidden.status_code == 403

        # Create a card in Dec-26 with initial bill & use
        c = client.post(
            "/api/v1/credit-cards?billing_month=2026-12&initial_bill_amount=10000&initial_use_value=10",
            headers=admin_hdr,
            json={
                "card_label": "KOTAK8899",
                "bank_name": "Kotak",
                "last4": "8899",
                "holder_name": "Sanjay",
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
            "/api/v1/credit-cards?billing_month=2026-12&search=KOTAK8899", headers=admin_hdr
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
            "/api/v1/reports/manager-export?module=credit_cards&format=excel&billing_month=2026-12&search=KOTAK8899",
            headers=admin_hdr,
        )
        assert xlsx_r.status_code == 200
        assert xlsx_r.content[:2] == b"PK"
        wb = openpyxl.load_workbook(BytesIO(xlsx_r.content), data_only=True)
        flat = " ".join(str(v) for row in wb.active.iter_rows(values_only=True) for v in row if v is not None)
        assert "KOTAK8899" in flat
        assert "HDFC4853" not in flat

        pdf_r = client.get(
            "/api/v1/reports/manager-export?module=credit_cards&format=pdf&billing_month=2026-12&search=KOTAK8899",
            headers=admin_hdr,
        )
        assert pdf_r.status_code == 200
        assert pdf_r.content[:4] == b"%PDF"

        # Clean up tx deletion & card deletion
        del_tx = client.delete(f"/api/v1/credit-cards/transactions/{tx1.json()['id']}", headers=admin_hdr)
        assert del_tx.status_code == 204
        del_card = client.delete(f"/api/v1/credit-cards/{card_id}", headers=admin_hdr)
        assert del_card.status_code == 204
