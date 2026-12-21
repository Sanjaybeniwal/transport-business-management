"""Tests for Search & Filtered Excel/PDF Exports across all Manager modules."""

from datetime import date, datetime, timezone
from io import BytesIO
import os
import openpyxl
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
        "drivers",
        "parties",
        "routes",
        "brokerage_trips",
        "own_vehicle_trips",
        "round_trip_cycles",
        "vehicle_expenses",
        "fuel_pumps",
        "fuel_transactions",
        "self_vehicle_balances",
        "site_inquiries",
    ):
        db[col].delete_many({})
    db.users.insert_one(
        {
            "username": "admin_exp",
            "full_name": "Export Admin",
            "password_hash": hash_password("Secret123!"),
            "role": "admin",
            "is_active": True,
        }
    )
    yield
    sync_client.drop_database(settings.DATABASE_NAME)
    sync_client.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_all_manager_search_and_filtered_excel_pdf_exports(client: TestClient):
    headers = {
        "Authorization": f"Bearer {client.post('/api/v1/auth/login', json={'username': 'admin_exp', 'password': 'Secret123!'}).json()['access_token']}"
    }

    # Seed representative records across modules
    drv = client.post("/api/v1/drivers", headers=headers, json={"name": "Suresh Driver", "phone": "+91 98111 11111", "monthly_salary": 20000}).json()
    client.post("/api/v1/vehicles", headers=headers, json={"vehicle_no": "MH04MR6328", "ownership_type": "OWNED_COMMERCIAL", "assigned_driver_id": drv["id"], "monthly_emi": 48264, "km_rate": 18})
    client.post("/api/v1/vehicles", headers=headers, json={"vehicle_no": "HR20AE2238", "ownership_type": "OWNED_SUPPORT"})
    client.post("/api/v1/routes", headers=headers, json={"origin": "Bhiwandi", "destination": "Ludhiana", "reference_party_fair": 53000})
    client.post("/api/v1/routes", headers=headers, json={"origin": "Vapi", "destination": "Jaipur", "reference_party_fair": 32000})

    client.post("/api/v1/brokerage-trips", headers=headers, json={"financial_year": "2026-27", "trip_date": "2026-10-01", "vehicle_no": "MH04LY6544", "from_location": "Sohna", "to_location": "Kandiwali", "transporter_name": "SKCM GGN", "operator_name": "KTS Bombay", "party_billing": {"fair": 28000, "mamul": 300}, "operator_payable": {"fair": 28000, "mamul": 1300}})
    client.post("/api/v1/brokerage-trips", headers=headers, json={"financial_year": "2026-27", "trip_date": "2026-10-02", "vehicle_no": "HR55BF9566", "from_location": "Vapi", "to_location": "Ambala", "transporter_name": "Vinod Vapi", "operator_name": "Euro Foji", "party_billing": {"fair": 40000, "mamul": 500}, "operator_payable": {"fair": 38000, "mamul": 1000}})

    ot1 = client.post("/api/v1/own-fleet/trips", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "trip_date": "2026-10-05", "from_location": "Bhiwandi", "to_location": "Ludhiana", "transporter_name": "Sethi Godara", "fair": 53000}).json()
    ot2 = client.post("/api/v1/own-fleet/trips", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "trip_date": "2026-10-08", "from_location": "Vapi", "to_location": "Jammu", "transporter_name": "Nikhil Vapi", "fair": 65000}).json()
    client.post("/api/v1/own-fleet/cycles", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "cycle_label": "C1=Alpha", "trip_ids": [ot1["id"]], "start_km": 1000, "end_km": 2000})
    client.post("/api/v1/own-fleet/cycles", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "cycle_label": "C2=Beta", "trip_ids": [ot2["id"]], "start_km": 2000, "end_km": 3200})
    client.post("/api/v1/own-fleet/expenses", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "expense_date": "2026-10-10", "category": "SERVICE", "description": "Major 1st Service", "amount": 17650})
    client.post("/api/v1/own-fleet/expenses", headers=headers, json={"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "expense_date": "2026-10-12", "category": "GPS", "description": "GPS Renewal", "amount": 8916})

    pump = client.post("/api/v1/fuel-pumps", headers=headers, json={"name": "Test Pump", "opening_balance": 0}).json()
    client.post(f"/api/v1/fuel-pumps/{pump['id']}/transactions", headers=headers, json={"tx_date": "2026-10-01", "tx_type": "CREDIT_PAYMENT", "credit_amount": 50000})
    client.post(f"/api/v1/fuel-pumps/{pump['id']}/transactions", headers=headers, json={"tx_date": "2026-10-02", "tx_type": "DIESEL_FILL", "vehicle_no": "MH04LY6544", "quantity_liters": 200, "diesel_amount": 19000})

    client.post("/api/v1/self-balances", headers=headers, json={"trip_date": "2026-04-22", "vehicle_no": "MH04MR6328", "from_location": "Bhiwandi", "to_location": "Gurgaon", "transporter_name": "Vijaypal Bombay", "fair": 10000})

    # Seed one website inquiry directly for admin search + export check
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    sync_client[settings.DATABASE_NAME].site_inquiries.insert_one({
        "name": "Deepak Traders", "phone": "+91 99111 22233", "from_location": "JNPT",
        "to_location": "Baddi", "status": "NEW", "created_at": datetime.now(timezone.utc),
    })
    sync_client.close()

    # Verify search filters return exact matching subset in Excel & PDF across ALL 11 modules
    cases = [
        ("brokerage", {"financial_year": "2026-27", "search": "SKCM"}, "MH04LY6544", "HR55BF9566"),
        ("own_trips", {"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "search": "Ludhiana"}, "Ludhiana", "Jammu"),
        ("own_cycles", {"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "search": "Alpha"}, "C1=Alpha", "C2=Beta"),
        ("own_expenses", {"vehicle_no": "MH04MR6328", "financial_year": "2026-27", "search": "Service"}, "Major 1st Service", "GPS Renewal"),
        ("pump", {"pump_id": pump["id"], "search": "MH04LY6544"}, "MH04LY6544", "CREDIT_PAYMENT"),
        ("self_balance", {"status_filter": "OPEN", "search": "Vijaypal"}, "Vijaypal Bombay", "ZZZ_NOT_PRESENT"),
        ("vehicles", {"ownership_type": "OWNED_COMMERCIAL", "search": "Suresh"}, "MH04MR6328", "HR20AE2238"),
        ("parties", {"search": "SKCM"}, "SKCM GGN", "Nikhil Vapi"),
        ("drivers", {"search": "Suresh"}, "Suresh Driver", "ZZZ_NOT_PRESENT"),
        ("routes", {"search": "Ludhiana"}, "Ludhiana", "Jaipur"),
        ("inquiries", {"search": "Baddi"}, "Deepak Traders", "ZZZ_NOT_PRESENT"),
    ]

    for mod, params, must_have, must_exclude in cases:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        ex = client.get(f"/api/v1/reports/manager-export?module={mod}&format=excel&{qs}", headers=headers)
        assert ex.status_code == 200, f"Excel failed for {mod}: {ex.text}"
        wb = openpyxl.load_workbook(BytesIO(ex.content), data_only=True)
        flat = " ".join(str(c) for row in wb.active.iter_rows(values_only=True) for c in row if c is not None)
        assert must_have in flat, f"{mod} Excel missing {must_have}"
        assert must_exclude not in flat, f"{mod} Excel leaked unfiltered {must_exclude}"

        pdf = client.get(f"/api/v1/reports/manager-export?module={mod}&format=pdf&{qs}", headers=headers)
        assert pdf.status_code == 200, f"PDF failed for {mod}: {pdf.text}"
        assert pdf.content.startswith(b"%PDF-")

    # Also verify Driver Report search parameter filters cleanly
    dr = client.get("/api/v1/own-fleet/driver-report?financial_year=2026-27&search=Jammu", headers=headers).json()
    assert dr["summary"]["trip_count"] == 1
    assert dr["trip_rows"][0]["to_location"] == "Jammu"
