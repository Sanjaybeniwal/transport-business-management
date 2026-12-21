"""Phase 7 verification: full reconciliation against BUTS_2026-27.xlsx true totals."""

from io import BytesIO
import os
from pathlib import Path
import openpyxl
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402

REF_WORKBOOK = Path(
    "/Users/sanjaybeniwal/.gemini/antigravity/brain/686d8d86-6c71-4165-8e5d-febced88f305/.user_uploaded/media_1797759682049_885b9a54.xlsx"
)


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
    db.users.insert_one(
        {
            "username": "admin_p7",
            "full_name": "Phase 7 Verifier",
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


@pytest.mark.skipif(
    not REF_WORKBOOK.exists(),
    reason="Reference workbook media_1797759682049_885b9a54.xlsx not present",
)
def test_full_buts_workbook_reconciliation(client: TestClient):
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_p7", "password": "Secret123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    imp = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={
            "file": (
                "BUTS_2026-27.xlsx",
                REF_WORKBOOK.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert imp.status_code == 200
    imp_body = imp.json()
    assert imp_body["counts"] == {
        "vehicles_upserted": 4,
        "brokerage_trips_upserted": 180,
        "own_trips_upserted": 17,
        "cycles_upserted": 6,
        "expenses_inserted": 6,
        "pump_txs_inserted": 9,
        "self_balances_upserted": 27,
        "baselines_upserted": 1,
    }
    assert any("1930-11-13" in w for w in imp_body["warnings"])

    # 1. Brokerage (#OP & $SP) true totals — fixes Excel $SP H2:H159 truncation bug
    brok = client.get("/api/v1/brokerage-trips?limit=1", headers=headers).json()
    s = brok["summary"]
    assert s["trip_count"] == 180
    assert s["operator"] == {
        "fair": 5386000.0,
        "mamul": 238000.0,
        "advance": 3723848.0,
        "balance": 1424152.0,
        "hammali_tds": 0.0,
        "net_amount": 1424152.0,
        "bal_pay": 0.0,
        "gap": 1424152.0,
        "pod_submitted_count": 68,
        "pod_pending_count": 112,
    }
    assert s["party"] == {
        "fair": 5393000.0,
        "mamul": 56300.0,
        "advance": 4860900.0,
        "balance": 475800.0,
        "hammali_tds": 168190.0,
        "net_amount": 643990.0,
        "bal_pay": 451700.0,
        "gap": 192290.0,
        "pod_submitted_count": 117,
        "pod_pending_count": 63,
    }
    # Margin = (5,393,000 - 56,300) - (5,386,000 - 238,000) = 188,700
    assert s["gross_margin"] == 188700.0

    # 2. MH04MR6328 FY 2026-27 + FY 2025-26 baseline + Till Today P&L (P&L3628)
    pnl_3628 = client.get(
        "/api/v1/own-fleet/pnl?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=headers,
    ).json()
    fy_3628 = pnl_3628["selected_fy"]
    assert fy_3628["fair_total"] == 580500.0
    assert fy_3628["comi_ext_total"] == 13568.0
    assert fy_3628["advance_total"] == 489650.0  # Fixes Excel #REF! H1
    assert fy_3628["balance_total"] == 77282.0
    assert fy_3628["dr_advance_total"] == 248637.0
    assert fy_3628["uria_total"] == 8280.0
    assert fy_3628["toll_ext_total"] == 98000.0
    assert fy_3628["trip_profit_loss_total"] == 212015.0
    assert fy_3628["emi_total"] == 144792.0
    assert fy_3628["emi_count"] == 3
    assert fy_3628["driver_plus_minus_total"] == 96014.0
    assert fy_3628["overheads_total"] == 57916.0
    assert fy_3628["net_profit_loss"] == -86707.0

    base_3628 = next(
        (b for b in pnl_3628["by_fy"] if "2025-26" in b["label"]), None
    )
    assert base_3628 is not None
    assert base_3628["net_profit_loss"] == 37811.0

    till_3628 = pnl_3628["till_today"]
    assert till_3628["emi_count"] == 8
    assert till_3628["net_profit_loss"] == round(37811.0 - 86707.0, 2)

    # 3. MH04NJ4524 FY 2026-27 P&L (P&L4524)
    pnl_4524 = client.get(
        "/api/v1/own-fleet/pnl?vehicle_no=MH04NJ4524&financial_year=2026-27",
        headers=headers,
    ).json()
    fy_4524 = pnl_4524["selected_fy"]
    assert fy_4524["fair_total"] == 54500.0
    assert fy_4524["advance_total"] == 40000.0
    assert fy_4524["balance_total"] == 14500.0
    assert fy_4524["dr_advance_total"] == 26690.0
    assert fy_4524["toll_ext_total"] == 6500.0
    assert fy_4524["trip_profit_loss_total"] == 21310.0
    assert fy_4524["emi_total"] == 50549.0
    assert fy_4524["emi_count"] == 1
    assert fy_4524["net_profit_loss"] == -29239.0

    # 4. Pump Ledger (fixes #REF! running balance)
    pumps = client.get("/api/v1/fuel-pumps", headers=headers).json()
    assert len(pumps) == 1
    pump_ledger = client.get(
        f"/api/v1/fuel-pumps/{pumps[0]['id']}/transactions", headers=headers
    ).json()
    assert pump_ledger["summary"]["total_liters"] == 1376.0
    assert pump_ledger["summary"]["total_credit"] == 140000.0
    assert pump_ledger["summary"]["total_diesel"] == 129446.0
    assert pump_ledger["summary"]["closing_balance"] == 10554.0

    # 5. Self Vehicle Balance — includes Row 3 (2,000) & hidden settled rows (44,500 received)
    sv = client.get("/api/v1/self-balances?limit=5", headers=headers).json()
    sv_sum = sv["summary"]
    assert sv_sum["total_count"] == 27
    assert sv_sum["total_balance"] == 113500.0
    assert sv_sum["total_received"] == 44500.0
    assert sv_sum["total_difference"] == 69000.0
    assert sv_sum["open_difference"] == 67500.0  # Excludes 1,500 Cammistion settled row

    # 6. Exported OpenPyXL workbook contains zero #REF! artifacts
    exp = client.get(
        "/api/v1/reports/export-excel?financial_year=2026-27", headers=headers
    )
    assert exp.status_code == 200
    wb = openpyxl.load_workbook(BytesIO(exp.content), data_only=False)
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str):
                    assert "#REF!" not in val


FINAL_WORKBOOK = Path(
    "/Users/sanjaybeniwal/.gemini/antigravity/brain/686d8d86-6c71-4165-8e5d-febced88f305/.user_uploaded/media_1797763780757_7533fb82.xlsx"
)


@pytest.mark.skipif(
    not FINAL_WORKBOOK.exists(),
    reason="Final workbook media_1797763780757_7533fb82.xlsx not present",
)
def test_final_buts_workbook_reconciliation_and_idempotency(client: TestClient):
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in (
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
    sync_client.close()

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin_p7", "password": "Secret123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    payload_bytes = FINAL_WORKBOOK.read_bytes()
    imp = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={
            "file": (
                "BUTS_2026-27-2.xlsx",
                payload_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert imp.status_code == 200
    assert imp.json()["counts"] == {
        "vehicles_upserted": 4,
        "brokerage_trips_upserted": 180,
        "own_trips_upserted": 69,
        "cycles_upserted": 21,
        "expenses_inserted": 15,
        "pump_txs_inserted": 312,
        "self_balances_upserted": 27,
        "baselines_upserted": 1,
    }

    # Re-importing same workbook must insert 0 duplicate expenses/pump txs
    imp2 = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={
            "file": (
                "BUTS_2026-27-2.xlsx",
                payload_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert imp2.status_code == 200
    assert imp2.json()["counts"]["expenses_inserted"] == 0
    assert imp2.json()["counts"]["pump_txs_inserted"] == 0

    pumps = client.get("/api/v1/fuel-pumps", headers=headers).json()
    assert len(pumps) == 1
    pump_ledger = client.get(
        f"/api/v1/fuel-pumps/{pumps[0]['id']}/transactions", headers=headers
    ).json()
    assert pump_ledger["summary"] == {
        "opening_balance": -82447.0,
        "total_liters": 50808.0,
        "total_credit": 4685811.0,
        "total_diesel": 4759657.0,
        "closing_balance": -156293.0,
    }

    pnl_3628 = client.get(
        "/api/v1/own-fleet/pnl?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=headers,
    ).json()["selected_fy"]
    assert pnl_3628["fair_total"] == 2204400.0
    assert pnl_3628["emi_count"] == 9
    assert pnl_3628["emi_total"] == 434376.0
    assert pnl_3628["overheads_total"] == 91566.0
    assert pnl_3628["driver_plus_minus_total"] == 320796.0

    # Verify latest records come first (descending date order) across modules
    tx_dates = [t["tx_date"] for t in pump_ledger["items"]]
    assert tx_dates == sorted(tx_dates, reverse=True)
    own_trips = client.get(
        "/api/v1/own-fleet/trips?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=headers,
    ).json()
    own_dates = [t["trip_date"] for t in own_trips]
    assert own_dates == sorted(own_dates, reverse=True)
    sv_items = client.get("/api/v1/self-balances", headers=headers).json()["items"]
    sv_dates = [x["trip_date"] for x in sv_items]
    assert sv_dates == sorted(sv_dates, reverse=True)

    # Round-trip test: Export format=buts backup -> wipe DB -> re-import backup -> verify 100% parity
    backup_resp = client.get(
        "/api/v1/reports/export-excel?financial_year=2026-27&format=buts",
        headers=headers,
    )
    assert backup_resp.status_code == 200
    wb_bak = openpyxl.load_workbook(BytesIO(backup_resp.content), data_only=False)
    assert wb_bak.sheetnames == [
        "#OP",
        "MH04MR6328",
        "Pump",
        "MH04NJ4524",
        "$SP",
        "P&L3628",
        "P&L4524",
        "Self Vehicle Balance",
    ]

    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in (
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
    sync_client.close()

    reimp = client.post(
        "/api/v1/reports/import-excel?financial_year=2026-27",
        headers=headers,
        files={
            "file": (
                "BUTS_2026-27_Backup.xlsx",
                backup_resp.content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert reimp.status_code == 200
    assert reimp.json()["counts"] == {
        "vehicles_upserted": 4,
        "brokerage_trips_upserted": 180,
        "own_trips_upserted": 69,
        "cycles_upserted": 21,
        "expenses_inserted": 15,
        "pump_txs_inserted": 312,
        "self_balances_upserted": 27,
        "baselines_upserted": 1,
    }

    pumps_rt = client.get("/api/v1/fuel-pumps", headers=headers).json()
    pump_rt_summary = client.get(
        f"/api/v1/fuel-pumps/{pumps_rt[0]['id']}/transactions", headers=headers
    ).json()["summary"]
    assert pump_rt_summary == {
        "opening_balance": -82447.0,
        "total_liters": 50808.0,
        "total_credit": 4685811.0,
        "total_diesel": 4759657.0,
        "closing_balance": -156293.0,
    }

    pnl_rt = client.get(
        "/api/v1/own-fleet/pnl?vehicle_no=MH04MR6328&financial_year=2026-27",
        headers=headers,
    ).json()
    assert pnl_rt["selected_fy"]["fair_total"] == 2204400.0
    assert pnl_rt["selected_fy"]["emi_total"] == 434376.0
    assert pnl_rt["selected_fy"]["overheads_total"] == 91566.0
    assert pnl_rt["selected_fy"]["driver_plus_minus_total"] == 320796.0
    assert pnl_rt["till_today"]["net_profit_loss"] == -58533.0
    assert client.get("/api/v1/self-balances?limit=5", headers=headers).json()["summary"]["open_difference"] == 67500.0
