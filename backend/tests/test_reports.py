"""Phase 6 tests: OpenPyXL Excel Import/Export and ReportLab PDF endpoints."""

from datetime import date, datetime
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
        "parties",
        "brokerage_trips",
        "own_vehicle_trips",
        "round_trip_cycles",
        "vehicle_expenses",
        "vehicle_fy_baselines",
        "fuel_pumps",
        "fuel_transactions",
        "self_vehicle_balances",
    ):
        db[col].delete_many({})
    db.users.insert_many(
        [
            {
                "username": "admin_p6",
                "full_name": "Admin",
                "password_hash": hash_password("Secret123!"),
                "role": "admin",
                "is_active": True,
            },
            {
                "username": "viewer_p6",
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


def _build_sample_workbook_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws_op = wb.active
    ws_op.title = "#OP"
    ws_op.append(["Summary"])
    ws_op.append(["S.No", "Date", "Vehicle No.", "From", "To", "Transporter", "Opreter", "Fair", "Mamul", "Advance", "Balance", "Adv Pay date", "Hammali/TDS", "POD Status", "POD Date", "Balance", "Bal. Pay", "Gap", "Bal. Pay date", "Remarks"])
    ws_op.append([1, date(2026, 5, 6), "MH04KU3389", "Sohna", "Kandiwali", "SKCM GGN", "Euro Foji", 28000, 1300, "=5000+17000+4700", 0, date(2026, 5, 7), 0, "Submitted", None, 0, 0, 0, datetime(1899, 12, 30), "Nil"])

    ws_sp = wb.create_sheet("$SP")
    ws_sp.append(["Summary"])
    ws_sp.append([c.value for c in ws_op[2]])
    ws_sp.append([1, date(2026, 5, 6), "MH04KU3389", "Sohna", "Kandiwali", "SKCM GGN", "Euro Foji", 28000, 300, 25700, 2000, date(2026, 5, 7), 1500, "Submitted", None, 3500, 3500, 0, date(2026, 8, 1), "Nil"])

    ws_pump = wb.create_sheet("Pump")
    ws_pump["A1"] = "Hamsafer Indian Oil Pump"
    ws_pump.append([])
    ws_pump["A3"] = date(2026, 12, 6)
    ws_pump["B3"] = "Cred Pay"
    ws_pump["D3"] = 50000
    ws_pump["H4"] = "MH04MR6328"
    ws_pump["I4"] = "U7751"
    ws_pump["J4"] = "36957"
    ws_pump["O4"] = date(1930, 11, 13)  # suspicious 1930 date

    ws_m = wb.create_sheet("MH04MR6328")
    ws_m.append([])
    ws_m.append(["MH04MR6328"])
    ws_m.append(["S.No", "Date", "From", "To", "Transporter", "Fair", "Comi+Ext", "Advance", "Balance", "Adv Pay date", "Start KM", "End KM", "Dr Advance", "Uria", "Toll &Ext", "Total KM", "KM*", "EMI", "Trip Profit/loss", "Trip", "Driver +/-", "Notes"])
    ws_m.append([53, date(2026, 10, 13), "Dhuri", "Bhiwandi", "Baba Jasnath", 38000, 1300, 36700, 0, date(2026, 10, 17), 97865, 101567, 0, 0, 0, 3702, 66636, 48264, 36700, "15=95", "=Q4-53060+6615", "19000 pay"])
    ws_m.merge_cells("T4:T4")

    ws_sv = wb.create_sheet("Self Vehicle Balance")
    ws_sv.append([])
    ws_sv.append(["S.No", "Date", "Vehicle No.", "From", "To", "Transporter", "Fair", "Comi+Ext", "Advance", "Balance", "Adv Pay date", "Balance Rcd", "Date", "Diffrence", "Remarks"])
    ws_sv.append([1, date(2025, 7, 2), "NL01AC9588", "Jaipur", "Bombay", "Raja Tempo", 25000, 200, 22800, 2000, date(2025, 7, 4), 0, None, 2000, None])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_excel_import_export_and_all_pdfs(client: TestClient):
    headers = _auth(client, "admin_p6")
    viewer_headers = _auth(client, "viewer_p6")

    sample_xlsx = _build_sample_workbook_bytes()

    # Viewer blocked from importing
    denied = client.post(
        "/api/v1/reports/import-excel",
        headers=viewer_headers,
        files={"file": ("sample.xlsx", sample_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert denied.status_code == 403

    imp = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={"file": ("BUTS 2026-27.xlsx", sample_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert imp.status_code == 200
    body = imp.json()
    assert body["counts"]["vehicles_upserted"] >= 1
    assert body["counts"]["brokerage_trips_upserted"] == 1
    assert body["counts"]["own_trips_upserted"] == 1
    assert body["counts"]["cycles_upserted"] == 1
    assert body["counts"]["pump_txs_inserted"] == 1
    assert body["counts"]["self_balances_upserted"] == 1
    assert any("1930-11-13" in w for w in body["warnings"])

    # Verify multi-tranche formula '=5000+17000+4700' parsed as 3 tranches totaling 26700
    trips = client.get("/api/v1/brokerage-trips", headers=headers).json()["items"]
    assert len(trips) == 1
    assert trips[0]["operator_payable"]["advance_total"] == 26700
    assert len(trips[0]["operator_payable"]["advance_tranches"]) == 3
    trip_id = trips[0]["id"]

    # Export Excel
    exp = client.get("/api/v1/reports/export-excel?financial_year=2026-27", headers=headers)
    assert exp.status_code == 200
    wb_out = openpyxl.load_workbook(BytesIO(exp.content), data_only=False)
    assert set(["$SP", "#OP", "Brokerage Margin", "Own Fleet Trips", "Pump Ledger", "Self Vehicle Balance"]).issubset(
        set(wb_out.sheetnames)
    )
    assert wb_out["$SP"]["A2"].value == 1

    # PDF 1: Brokerage Trip Slip
    p1 = client.get(f"/api/v1/reports/pdf/brokerage-trip/{trip_id}", headers=headers)
    assert p1.status_code == 200
    assert p1.headers["content-type"] == "application/pdf"
    assert p1.content.startswith(b"%PDF-")

    # PDF 2: Outstanding Statement
    p2 = client.get("/api/v1/reports/pdf/outstanding?side=PARTY_RECEIVABLE", headers=headers)
    assert p2.status_code == 200
    assert p2.content.startswith(b"%PDF-")

    # PDF 3: Driver Cycle Slip
    cycles = client.get("/api/v1/own-fleet/cycles?vehicle_no=MH04MR6328", headers=headers).json()
    p3 = client.get(f"/api/v1/reports/pdf/driver-cycle/{cycles[0]['id']}", headers=headers)
    assert p3.status_code == 200
    assert p3.content.startswith(b"%PDF-")

    # PDF 4: Vehicle P&L
    p4 = client.get("/api/v1/reports/pdf/vehicle-pnl?vehicle_no=MH04MR6328", headers=headers)
    assert p4.status_code == 200
    assert p4.content.startswith(b"%PDF-")

    # PDF 5: Pump Ledger
    pumps = client.get("/api/v1/fuel-pumps", headers=headers).json()
    p5 = client.get(f"/api/v1/reports/pdf/pump/{pumps[0]['id']}", headers=headers)
    assert p5.status_code == 200
    assert p5.content.startswith(b"%PDF-")


def test_reset_database_data(client: TestClient):
    headers = _auth(client, "admin_p6")
    viewer_headers = _auth(client, "viewer_p6")

    # Non-admin blocked
    denied = client.post(
        "/api/v1/reports/reset-data",
        headers=viewer_headers,
        json={"confirm_text": "RESET"},
    )
    assert denied.status_code == 403

    # Wrong confirmation rejected without wiping data
    bad_confirm = client.post(
        "/api/v1/reports/reset-data",
        headers=headers,
        json={"confirm_text": "NOPE"},
    )
    assert bad_confirm.status_code == 400
    assert len(client.get("/api/v1/brokerage-trips", headers=headers).json()["items"]) == 1

    # Admin reset clears operational collections while preserving users
    res = client.post(
        "/api/v1/reports/reset-data",
        headers=headers,
        json={"confirm_text": "RESET"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "reset_complete"
    assert body["deleted_counts"]["brokerage_trips"] == 1
    assert body["deleted_counts"]["own_vehicle_trips"] == 1
    assert body["total_deleted"] >= 5

    # Data is gone, and admin user still works to re-import
    assert client.get("/api/v1/brokerage-trips", headers=headers).json()["items"] == []
    assert client.get("/api/v1/vehicles", headers=headers).json() == []
    assert client.get("/api/v1/fuel-pumps", headers=headers).json() == []

    sample_xlsx = _build_sample_workbook_bytes()
    reimp = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={
            "file": (
                "BUTS 2026-27.xlsx",
                sample_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert reimp.status_code == 200
    assert reimp.json()["counts"]["brokerage_trips_upserted"] == 1

