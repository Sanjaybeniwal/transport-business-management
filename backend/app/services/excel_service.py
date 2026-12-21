"""OpenPyXL Excel import (BUTS 2026-27.xlsx migration) and formatted workbook export."""

from datetime import date, datetime, timezone
from io import BytesIO
import re
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

_VEHICLE_PLATE_RE = re.compile(r"^[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{3,4}$")


def _extract_vehicle_plate(raw: Any) -> Optional[str]:
    """Normalize and validate an Indian vehicle plate like 'MH04LE-6544' or 'MH04JU0807+Ac Pay'."""
    if raw is None:
        return None
    head = str(raw).split("+", 1)[0]
    cleaned = re.sub(r"[\s\-]", "", head).upper()
    if _VEHICLE_PLATE_RE.match(cleaned):
        return cleaned
    return None
from app.schemas.brokerage import compute_ledger_side, compute_margin
from app.schemas.brokerage import AdvanceTranche, LedgerSideInput
from app.schemas.own_fleet import (
    DrAdvanceTranche,
    compute_cycle_fields,
    compute_own_trip_fields,
)

HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
TOTAL_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
TOTAL_FONT = Font(bold=True, size=10)


def _to_date(val: Any) -> Optional[date]:
    """Convert Excel cell value to Python date, filtering out 1899-12-30 zero-date artifacts."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, datetime):
        d = val.date()
    elif isinstance(val, date):
        d = val
    elif isinstance(val, str):
        s = val.strip()
        if not s or s.startswith("#") or s.upper() == "NA":
            return None
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                d = datetime.strptime(s[:10], fmt).date()
                break
            except ValueError:
                continue
        else:
            return None
    else:
        return None

    if d <= date(1900, 1, 2):
        return None
    return d


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return round(float(val), 2)
    if isinstance(val, str):
        s = val.strip()
        if not s or s.startswith("#"):
            return default
        try:
            return round(float(s.replace(",", "")), 2)
        except ValueError:
            return default
    return default


def _parse_sum_expression(formula_or_val: Any, cached_val: Any) -> List[float]:
    """Extract tranche amounts from Excel formulas like '=5000+17000+4700'."""
    if isinstance(formula_or_val, str) and formula_or_val.startswith("="):
        expr = formula_or_val[1:].strip()
        if re.fullmatch(r"[0-9+\-.\s]+", expr):
            tokens = re.findall(r"[+\-]?\d+(?:\.\d+)?", expr.replace(" ", ""))
            nums = [round(float(tok), 2) for tok in tokens]
            if nums:
                return nums
    val = _to_float(cached_val if cached_val is not None else formula_or_val, 0.0)
    return [val] if val != 0 else []


async def _ensure_party(
    db: AsyncIOMotorDatabase, name: str, party_type: str
) -> tuple[ObjectId, str]:
    clean = " ".join(name.strip().split())
    existing = await db.parties.find_one({"name": clean})
    if existing:
        if existing.get("party_type") != party_type and existing.get("party_type") != "BOTH":
            await db.parties.update_one(
                {"_id": existing["_id"]}, {"$set": {"party_type": "BOTH"}}
            )
        return existing["_id"], existing["name"]
    now = datetime.now(timezone.utc)
    res = await db.parties.insert_one(
        {
            "name": clean,
            "party_type": party_type,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
    )
    return res.inserted_id, clean


async def import_buts_workbook(
    db: AsyncIOMotorDatabase,
    file_bytes: bytes,
    user_id: ObjectId,
    financial_year: str = "2026-27",
) -> dict:
    """Import an Excel workbook matching BUTS 2026-27.xlsx structure into MongoDB."""
    wb_val = openpyxl.load_workbook(BytesIO(file_bytes), data_only=True)
    wb_frm = openpyxl.load_workbook(BytesIO(file_bytes), data_only=False)

    counts = {
        "vehicles_upserted": 0,
        "brokerage_trips_upserted": 0,
        "own_trips_upserted": 0,
        "cycles_upserted": 0,
        "expenses_inserted": 0,
        "pump_txs_inserted": 0,
        "self_balances_upserted": 0,
        "baselines_upserted": 0,
    }
    warnings: List[str] = []
    now = datetime.now(timezone.utc)

    # 1. Pump Sheet (Compliance Registry H*:R* + Pump Credit/Diesel A3:F*)
    if "Pump" in wb_val.sheetnames:
        ws_p = wb_val["Pump"]
        # Locate right-side Fleet compliance registry header ("Vehicle No." in col H)
        comp_start_row = 4
        for r in range(1, ws_p.max_row + 1):
            hdr_norm = re.sub(r"[^a-z]", "", str(ws_p.cell(r, 8).value or "").lower())
            if hdr_norm == "vehicleno":
                comp_start_row = r + 1
                break

        for r in range(comp_start_row, ws_p.max_row + 1):
            veh_raw = ws_p.cell(r, 8).value
            if not veh_raw or not str(veh_raw).strip():
                continue
            v_no = _extract_vehicle_plate(veh_raw)
            if not v_no:
                continue
            np_val = ws_p.cell(r, 14).value
            perm_val = ws_p.cell(r, 15).value
            tax_val = ws_p.cell(r, 16).value
            is_support = str(np_val).upper() == "NA" and str(perm_val).upper() == "NA"
            ownership = "OWNED_SUPPORT" if is_support else "OWNED_COMMERCIAL"

            perm_date = _to_date(perm_val)
            if perm_date and perm_date.year < 2000:
                warnings.append(
                    f"Pump!O{r} ({v_no} Permit) has suspicious date {perm_date.isoformat()}"
                )

            comp = {
                "insurance_expiry": d.isoformat()
                if (d := _to_date(ws_p.cell(r, 11).value))
                else None,
                "fitness_expiry": d.isoformat()
                if (d := _to_date(ws_p.cell(r, 12).value))
                else None,
                "pucc_expiry": d.isoformat()
                if (d := _to_date(ws_p.cell(r, 13).value))
                else None,
                "national_permit_expiry": d.isoformat()
                if (d := _to_date(np_val))
                else None,
                "permit_expiry": perm_date.isoformat() if perm_date else None,
                "tax_expiry": d.isoformat() if (d := _to_date(tax_val)) else None,
            }
            srv_km = ws_p.cell(r, 17).value
            srv_dt = _to_date(ws_p.cell(r, 18).value)
            srv = {
                "last_service_km": int(srv_km)
                if isinstance(srv_km, (int, float))
                else None,
                "last_service_date": srv_dt.isoformat() if srv_dt else None,
            }
            await db.vehicles.update_one(
                {"vehicle_no": v_no},
                {
                    "$set": {
                        "ownership_type": ownership,
                        "chassis_no": str(ws_p.cell(r, 9).value or "").strip() or None,
                        "engine_no": str(ws_p.cell(r, 10).value or "").strip() or None,
                        "compliance": comp,
                        "service": srv,
                        "is_active": True,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_at": now, "km_rate": 18.0},
                },
                upsert=True,
            )
            counts["vehicles_upserted"] += 1

        # Left table: Pump Ledger (A3:F*)
        pump_name = str(ws_p.cell(1, 1).value or "Hamsafer Indian Oil Pump").strip()
        opening_bal = 0.0
        for r in range(3, ws_p.max_row + 1):
            b_val = str(ws_p.cell(r, 2).value or "").strip().upper()
            if b_val == "BF":
                opening_bal = _to_float(ws_p.cell(r, 6).value, 0.0)
                break

        pump_doc = await db.fuel_pumps.find_one({"name": pump_name})
        if not pump_doc:
            res = await db.fuel_pumps.insert_one(
                {
                    "name": pump_name,
                    "opening_balance": opening_bal,
                    "qr_image_urls": [],
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            pump_oid = res.inserted_id
        else:
            pump_oid = pump_doc["_id"]
            if opening_bal != 0.0 and float(pump_doc.get("opening_balance", 0.0)) != opening_bal:
                await db.fuel_pumps.update_one(
                    {"_id": pump_oid},
                    {"$set": {"opening_balance": opening_bal, "updated_at": now}},
                )
            elif opening_bal == 0.0:
                opening_bal = float(pump_doc.get("opening_balance", 0.0))

        running = opening_bal
        for r in range(3, ws_p.max_row + 1):
            tx_date = _to_date(ws_p.cell(r, 1).value)
            desc = " ".join(str(ws_p.cell(r, 2).value or "").strip().split())
            if not tx_date or not desc:
                continue
            if desc.upper() == "BF":
                continue

            is_bill_row = "bill number" in desc.lower()
            qty = 0.0 if is_bill_row else _to_float(ws_p.cell(r, 3).value)
            cred = _to_float(ws_p.cell(r, 4).value)
            diesel = _to_float(ws_p.cell(r, 5).value)
            if cred == 0.0 and diesel == 0.0 and qty == 0.0:
                continue

            if tx_date.year < 2026:
                warnings.append(
                    f"Pump!A{r} ({desc}) has earlier-year date {tx_date.isoformat()}"
                )

            tx_type = "CREDIT_PAYMENT" if cred > 0 and diesel == 0 else "DIESEL_FILL"
            running = round(running + cred - diesel, 2)
            veh = None if is_bill_row else _extract_vehicle_plate(desc)
            source_ref = f"Pump!{r}"
            exists = await db.fuel_transactions.find_one(
                {
                    "pump_id": pump_oid,
                    "$or": [
                        {"source_ref": source_ref},
                        {
                            "source_ref": {"$exists": False},
                            "tx_date": tx_date.isoformat(),
                            "description": desc,
                            "credit_amount": cred,
                            "diesel_amount": diesel,
                        },
                    ],
                }
            )
            if not exists:
                await db.fuel_transactions.insert_one(
                    {
                        "pump_id": pump_oid,
                        "source_ref": source_ref,
                        "tx_date": tx_date.isoformat(),
                        "tx_type": tx_type,
                        "description": desc,
                        "vehicle_no": veh,
                        "quantity_liters": qty,
                        "credit_amount": cred,
                        "diesel_amount": diesel,
                        "running_balance": running,
                        "created_by": user_id,
                        "created_at": now,
                    }
                )
                counts["pump_txs_inserted"] += 1

        # Recompute chronological running balances so UI sort order matches balances
        pump_txs = (
            await db.fuel_transactions.find({"pump_id": pump_oid})
            .sort([("tx_date", 1), ("created_at", 1), ("_id", 1)])
            .to_list(length=5000)
        )
        run_bal = round(float(opening_bal), 2)
        for ptx in pump_txs:
            run_bal = round(
                run_bal + float(ptx.get("credit_amount", 0.0)) - float(ptx.get("diesel_amount", 0.0)),
                2,
            )
            if ptx.get("running_balance") != run_bal:
                await db.fuel_transactions.update_one(
                    {"_id": ptx["_id"]}, {"$set": {"running_balance": run_bal}}
                )

    # 2. Brokerage (#OP + $SP)
    if "#OP" in wb_val.sheetnames:
        ws_op_v = wb_val["#OP"]
        ws_op_f = wb_frm["#OP"]
        ws_sp_v = wb_val["$SP"] if "$SP" in wb_val.sheetnames else None
        ws_sp_f = wb_frm["$SP"] if "$SP" in wb_frm.sheetnames else None

        for r in range(3, ws_op_v.max_row + 1):
            s_no = ws_op_v.cell(r, 1).value
            t_date = _to_date(ws_op_v.cell(r, 2).value)
            veh_raw = ws_op_v.cell(r, 3).value
            if not isinstance(s_no, (int, float)) or not t_date or not veh_raw:
                continue

            v_no = " ".join(str(veh_raw).strip().split()).upper().replace(" ", "")
            from_loc = " ".join(str(ws_op_v.cell(r, 4).value or "").strip().split())
            to_loc = " ".join(str(ws_op_v.cell(r, 5).value or "").strip().split())
            trans_name = str(ws_op_v.cell(r, 6).value or "Unknown Transporter").strip()
            op_name = str(ws_op_v.cell(r, 7).value or "Unknown Operator").strip()

            t_id, trans_clean = await _ensure_party(db, trans_name, "TRANSPORTER")
            o_id, op_clean = await _ensure_party(db, op_name, "OPERATOR")

            # Also register market/attached vehicles so autocomplete & operator links work
            await db.vehicles.update_one(
                {"vehicle_no": v_no},
                {
                    "$setOnInsert": {
                        "ownership_type": "MARKET",
                        "default_operator_id": o_id,
                        "default_operator_name": op_clean,
                        "km_rate": 18.0,
                        "compliance": {},
                        "service": {},
                        "is_active": True,
                        "created_at": now,
                        "updated_at": now,
                    }
                },
                upsert=True,
            )

            # Operator side (#OP)
            op_adv_date = _to_date(ws_op_v.cell(r, 12).value)
            op_tranches = [
                AdvanceTranche(amount=a, pay_date=op_adv_date, mode="BANK")
                for a in _parse_sum_expression(
                    ws_op_f.cell(r, 10).value, ws_op_v.cell(r, 10).value
                )
            ]
            op_pod_raw = str(ws_op_v.cell(r, 14).value or "Pending").strip()
            op_pod = "Submitted" if op_pod_raw == "Submitted" else "Pending"
            op_side_in = LedgerSideInput(
                fair=_to_float(ws_op_v.cell(r, 8).value),
                mamul=_to_float(ws_op_v.cell(r, 9).value),
                advance_tranches=op_tranches,
                adv_pay_date=op_adv_date,
                hammali_tds=_to_float(ws_op_v.cell(r, 13).value),
                pod_status=op_pod,
                pod_date=_to_date(ws_op_v.cell(r, 15).value),
                bal_pay=_to_float(ws_op_v.cell(r, 17).value),
                bal_pay_date=_to_date(ws_op_v.cell(r, 19).value),
                remarks=str(ws_op_v.cell(r, 20).value or "").strip() or None,
                difference_note=str(ws_op_v.cell(r, 21).value or "").strip() or None,
            )

            # Party side ($SP)
            if ws_sp_v and ws_sp_f:
                sp_adv_date = _to_date(ws_sp_v.cell(r, 12).value)
                sp_tranches = [
                    AdvanceTranche(amount=a, pay_date=sp_adv_date, mode="BANK")
                    for a in _parse_sum_expression(
                        ws_sp_f.cell(r, 10).value, ws_sp_v.cell(r, 10).value
                    )
                ]
                sp_pod_raw = str(ws_sp_v.cell(r, 14).value or "Pending").strip()
                sp_pod = "Submitted" if sp_pod_raw == "Submitted" else "Pending"
                party_side_in = LedgerSideInput(
                    fair=_to_float(ws_sp_v.cell(r, 8).value, op_side_in.fair),
                    mamul=_to_float(ws_sp_v.cell(r, 9).value),
                    advance_tranches=sp_tranches,
                    adv_pay_date=sp_adv_date,
                    hammali_tds=_to_float(ws_sp_v.cell(r, 13).value),
                    pod_status=sp_pod,
                    pod_date=_to_date(ws_sp_v.cell(r, 15).value),
                    bal_pay=_to_float(ws_sp_v.cell(r, 17).value),
                    bal_pay_date=_to_date(ws_sp_v.cell(r, 19).value),
                    remarks=str(ws_sp_v.cell(r, 20).value or "").strip() or None,
                    difference_note=str(ws_sp_v.cell(r, 21).value or "").strip()
                    or None,
                )
            else:
                party_side_in = op_side_in

            party_doc = compute_ledger_side(party_side_in)
            op_doc = compute_ledger_side(op_side_in)
            margin_doc = compute_margin(party_doc, op_doc)

            await db.brokerage_trips.update_one(
                {"financial_year": financial_year, "s_no": int(s_no)},
                {
                    "$set": {
                        "trip_date": t_date.isoformat(),
                        "vehicle_no": v_no,
                        "from_location": from_loc,
                        "to_location": to_loc,
                        "transporter_id": t_id,
                        "transporter_name": trans_clean,
                        "operator_id": o_id,
                        "operator_name": op_clean,
                        "party_billing": party_doc,
                        "operator_payable": op_doc,
                        "margin": margin_doc,
                        "updated_by": user_id,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_by": user_id, "created_at": now},
                },
                upsert=True,
            )
            counts["brokerage_trips_upserted"] += 1

    # 3. Own-Vehicle Sheets (MH04MR6328, MH04NJ4524)
    for sheet_name, default_emi in [("MH04MR6328", 48264.0), ("MH04NJ4524", 50549.0)]:
        if sheet_name not in wb_val.sheetnames:
            continue
        ws_v = wb_val[sheet_name]
        ws_f = wb_frm[sheet_name]
        await db.vehicles.update_one(
            {"vehicle_no": sheet_name},
            {
                "$set": {"monthly_emi": default_emi, "km_rate": 18.0, "updated_at": now},
                "$setOnInsert": {
                    "ownership_type": "OWNED_COMMERCIAL",
                    "compliance": {},
                    "service": {},
                    "is_active": True,
                    "created_at": now,
                },
            },
            upsert=True,
        )

        # Map merged (or unmerged single-row) cycle ranges in col T (20)
        cycle_spans: List[Tuple[int, int, str]] = []
        covered_rows: set[int] = set()
        for mr in ws_v.merged_cells.ranges:
            if mr.min_col == 20 and mr.max_col == 20 and mr.min_row >= 4:
                lbl = str(ws_v.cell(mr.min_row, 20).value or "").strip()
                if lbl:
                    cycle_spans.append((mr.min_row, mr.max_row, lbl))
                    covered_rows.update(range(mr.min_row, mr.max_row + 1))
        for rr in range(4, ws_v.max_row + 1):
            if rr not in covered_rows:
                lbl = str(ws_v.cell(rr, 20).value or "").strip()
                if lbl:
                    cycle_spans.append((rr, rr, lbl))
                    covered_rows.add(rr)

        row_to_trip_id: Dict[int, ObjectId] = {}
        for r in range(4, ws_v.max_row + 1):
            s_no = ws_v.cell(r, 1).value
            t_date = _to_date(ws_v.cell(r, 2).value)
            if not isinstance(s_no, (int, float)) or not t_date:
                continue
            trans_name = str(ws_v.cell(r, 5).value or "Unknown").strip()
            t_id, trans_clean = await _ensure_party(db, trans_name, "TRANSPORTER")
            dr_tranches = [
                DrAdvanceTranche(amount=a, pay_date=t_date)
                for a in _parse_sum_expression(
                    ws_f.cell(r, 13).value, ws_v.cell(r, 13).value
                )
            ]
            calc = compute_own_trip_fields(
                _to_float(ws_v.cell(r, 6).value),
                _to_float(ws_v.cell(r, 7).value),
                _to_float(ws_v.cell(r, 8).value),
                dr_tranches,
                _to_float(ws_v.cell(r, 14).value),
                _to_float(ws_v.cell(r, 15).value),
            )
            adv_dt = _to_date(ws_v.cell(r, 10).value)
            res_t = await db.own_vehicle_trips.find_one_and_update(
                {
                    "vehicle_no": sheet_name,
                    "financial_year": financial_year,
                    "s_no": int(s_no),
                },
                {
                    "$set": {
                        "trip_date": t_date.isoformat(),
                        "from_location": str(ws_v.cell(r, 3).value or "").strip(),
                        "to_location": str(ws_v.cell(r, 4).value or "").strip(),
                        "transporter_id": t_id,
                        "transporter_name": trans_clean,
                        "adv_pay_date": adv_dt.isoformat() if adv_dt else None,
                        **calc,
                        "updated_by": user_id,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_by": user_id, "created_at": now},
                },
                upsert=True,
                return_document=True,
            )
            row_to_trip_id[r] = res_t["_id"]
            counts["own_trips_upserted"] += 1

            # Import EMI (col R = 18) if present
            emi_amt = _to_float(ws_v.cell(r, 18).value)
            if emi_amt > 0:
                emi_ref = f"{sheet_name}!R{r}"
                exists_emi = await db.vehicle_expenses.find_one(
                    {
                        "vehicle_no": sheet_name,
                        "financial_year": financial_year,
                        "$or": [
                            {"source_ref": emi_ref},
                            {
                                "source_ref": {"$exists": False},
                                "expense_date": t_date.isoformat(),
                                "category": "EMI",
                                "amount": emi_amt,
                            },
                        ],
                    }
                )
                if not exists_emi:
                    await db.vehicle_expenses.insert_one(
                        {
                            "vehicle_no": sheet_name,
                            "financial_year": financial_year,
                            "source_ref": emi_ref,
                            "expense_date": t_date.isoformat(),
                            "category": "EMI",
                            "description": f"EMI (Trip #{int(s_no)})",
                            "amount": emi_amt,
                            "created_by": user_id,
                            "created_at": now,
                        }
                    )
                    counts["expenses_inserted"] += 1

            # Check overhead in col U/V (e.g., Insurance / GPS / Service)
            u_frm = ws_f.cell(r, 21).value
            u_val = _to_float(ws_v.cell(r, 21).value)
            v_note = str(ws_v.cell(r, 22).value or "").strip()
            if u_val > 0 and not (isinstance(u_frm, str) and u_frm.startswith("=")):
                note_low = v_note.lower()
                cat = (
                    "INSURANCE"
                    if "ins" in note_low
                    else "GPS"
                    if "gps" in note_low
                    else "SERVICE"
                    if "serv" in note_low
                    else "OTHER"
                )
                ovh_ref = f"{sheet_name}!U{r}"
                exists_ovh = await db.vehicle_expenses.find_one(
                    {
                        "vehicle_no": sheet_name,
                        "financial_year": financial_year,
                        "$or": [
                            {"source_ref": ovh_ref},
                            {
                                "source_ref": {"$exists": False},
                                "expense_date": t_date.isoformat(),
                                "category": cat,
                                "amount": u_val,
                            },
                        ],
                    }
                )
                if not exists_ovh:
                    await db.vehicle_expenses.insert_one(
                        {
                            "vehicle_no": sheet_name,
                            "financial_year": financial_year,
                            "source_ref": ovh_ref,
                            "expense_date": t_date.isoformat(),
                            "category": cat,
                            "description": v_note or cat,
                            "amount": u_val,
                            "created_by": user_id,
                            "created_at": now,
                        }
                    )
                    counts["expenses_inserted"] += 1

        # Create round-trip cycles from T ranges, aggregating all Driver +/- formulas inside the span
        for r1, r2, lbl in cycle_spans:
            tids = [row_to_trip_id[rr] for rr in range(r1, r2 + 1) if rr in row_to_trip_id]
            if not tids:
                continue
            start_km = int(_to_float(ws_v.cell(r1, 11).value))
            end_km = max(int(_to_float(ws_v.cell(rr, 12).value)) for rr in range(r1, r2 + 1))
            if end_km < start_km:
                end_km = start_km
            notes_in_span = [
                str(ws_v.cell(rr, 22).value).strip()
                for rr in range(r1, r2 + 1)
                if ws_v.cell(rr, 22).value
            ]
            u_note = "; ".join(notes_in_span) if notes_in_span else None

            diesel_sum = 0.0
            bhatta_sum = 0.0
            for rr in range(r1, r2 + 1):
                uf = ws_f.cell(rr, 21).value
                uv = _to_float(ws_v.cell(rr, 21).value)
                if isinstance(uf, str) and uf.startswith("="):
                    q_ref = re.match(r"^=Q(\d+)", uf.replace(" ", ""), flags=re.IGNORECASE)
                    if q_ref and int(q_ref.group(1)) != rr:
                        warnings.append(
                            f"{sheet_name}!U{rr} references Q{q_ref.group(1)} instead of Q{rr} "
                            f"(Excel cached {uv:,.0f}); using cycle KM* calculation instead"
                        )
                    # Parse Excel formula like '=Q4-53060+6615' or '=Q8-55100+7897+1300'
                    body = re.sub(r"^=Q\d+", "", uf.replace(" ", ""), flags=re.IGNORECASE)
                    if re.fullmatch(r"(?:[+\-]\d+(?:\.\d+)?)+", body):
                        for sign, num in re.findall(r"([+\-])(\d+(?:\.\d+)?)", body):
                            amt = float(num)
                            if sign == "-":
                                diesel_sum += amt
                            else:
                                bhatta_sum += amt

            calc_c = compute_cycle_fields(
                start_km,
                end_km,
                18.0,
                round(diesel_sum, 2),
                round(bhatta_sum, 2),
            )
            cyc_res = await db.round_trip_cycles.find_one_and_update(
                {
                    "vehicle_no": sheet_name,
                    "financial_year": financial_year,
                    "cycle_label": lbl,
                },
                {
                    "$set": {
                        "trip_ids": tids,
                        **calc_c,
                        "settlement_note": u_note,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_by": user_id, "created_at": now},
                },
                upsert=True,
                return_document=True,
            )
            await db.own_vehicle_trips.update_many(
                {"_id": {"$in": tids}},
                {"$set": {"round_trip_cycle_id": cyc_res["_id"], "cycle_label": lbl}},
            )
            counts["cycles_upserted"] += 1

    # 4. P&L3628 / P&L6328 (2025-26 baseline)
    for pnl_sheet, target_veh in (("P&L3628", "MH04MR6328"), ("P&L6328", "MH04MR6328")):
        if pnl_sheet in wb_val.sheetnames:
            ws_pl = wb_val[pnl_sheet]
            if str(ws_pl.cell(2, 3).value or "").strip() == "2025-26":
                fair_b = _to_float(ws_pl.cell(2, 6).value)
                comi_b = _to_float(ws_pl.cell(2, 7).value)
                adv_b = _to_float(ws_pl.cell(2, 8).value)
                bal_b = _to_float(ws_pl.cell(2, 9).value)
                dr_b = _to_float(ws_pl.cell(2, 10).value)
                uria_b = _to_float(ws_pl.cell(2, 11).value)
                toll_b = _to_float(ws_pl.cell(2, 12).value)
                emi_b = _to_float(ws_pl.cell(2, 13).value)
                drv_b = _to_float(ws_pl.cell(2, 15).value)
                emi_cnt_cell = wb_frm[pnl_sheet].cell(2, 16).value
                emi_cnt_b = int(emi_cnt_cell) if isinstance(emi_cnt_cell, (int, float)) and emi_cnt_cell > 0 else 5
                net_b = round(fair_b - comi_b - dr_b - uria_b - toll_b - emi_b - drv_b, 2)
                await db.vehicle_fy_baselines.update_one(
                    {"vehicle_no": target_veh, "financial_year": "2025-26"},
                    {
                        "$set": {
                            "fair_total": fair_b,
                            "comi_ext_total": comi_b,
                            "advance_total": adv_b,
                            "balance_total": bal_b,
                            "dr_advance_total": dr_b,
                            "uria_total": uria_b,
                            "toll_ext_total": toll_b,
                            "emi_total": emi_b,
                            "emi_count": emi_cnt_b,
                            "driver_plus_minus_total": drv_b,
                            "overheads_total": 0.0,
                            "net_profit_loss": net_b,
                            "updated_at": now,
                        }
                    },
                    upsert=True,
                )
                counts["baselines_upserted"] += 1
            break

    # 5. Self Vehicle Balance
    if "Self Vehicle Balance" in wb_val.sheetnames:
        ws_sv = wb_val["Self Vehicle Balance"]
        for r in range(3, ws_sv.max_row + 1):
            t_date = _to_date(ws_sv.cell(r, 2).value)
            v_raw = ws_sv.cell(r, 3).value
            if not t_date or not v_raw:
                continue
            v_no = " ".join(str(v_raw).strip().split()).upper().replace(" ", "")
            fair = _to_float(ws_sv.cell(r, 7).value)
            comi = _to_float(ws_sv.cell(r, 8).value)
            adv = _to_float(ws_sv.cell(r, 9).value)
            bal = round(fair - comi - adv, 2)
            rcd = _to_float(ws_sv.cell(r, 12).value)
            diff = round(bal - rcd, 2)
            rem = str(ws_sv.cell(r, 15).value or "").strip() or None
            is_settled = diff <= 0 or (rem is not None and rem.lower() in ("nil", "cammistion"))
            s_no_val = int(_to_float(ws_sv.cell(r, 1).value, r - 2))
            rcd_dt = _to_date(ws_sv.cell(r, 13).value)
            adv_dt = _to_date(ws_sv.cell(r, 11).value)

            await db.self_vehicle_balances.update_one(
                {
                    "trip_date": t_date.isoformat(),
                    "vehicle_no": v_no,
                    "fair": fair,
                    "s_no": s_no_val,
                },
                {
                    "$set": {
                        "from_location": str(ws_sv.cell(r, 4).value or "").strip(),
                        "to_location": str(ws_sv.cell(r, 5).value or "").strip(),
                        "transporter_name": str(ws_sv.cell(r, 6).value or "").strip(),
                        "comi_ext": comi,
                        "advance": adv,
                        "balance": bal,
                        "adv_pay_date": adv_dt.isoformat() if adv_dt else None,
                        "balance_rcd": rcd,
                        "receipt_date": rcd_dt.isoformat() if rcd_dt else None,
                        "difference": diff,
                        "remarks": rem,
                        "is_settled": is_settled,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"created_by": user_id, "created_at": now},
                },
                upsert=True,
            )
            counts["self_balances_upserted"] += 1

    return {"counts": counts, "warnings": warnings}


def _style_sheet(ws, header_row: int = 1, num_cols: Optional[List[int]] = None) -> None:
    ws.freeze_panes = f"A{header_row + 1}"
    for cell in ws[header_row]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    if num_cols:
        for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row):
            for c_idx in num_cols:
                if c_idx <= len(row):
                    row[c_idx - 1].number_format = "#,##0"
    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=8)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(
            max(max_len + 3, 10), 34
        )


async def export_workbook_bytes(
    db: AsyncIOMotorDatabase, financial_year: str = "2026-27"
) -> bytes:
    """Export all live TBMS collections into a clean, formula-accurate OpenPyXL workbook."""
    wb = openpyxl.Workbook()
    # Remove default sheet after creating ours
    ws_sp = wb.active
    ws_sp.title = "$SP"
    ws_op = wb.create_sheet("#OP")
    ws_margin = wb.create_sheet("Brokerage Margin")
    ws_own = wb.create_sheet("Own Fleet Trips")
    ws_pump = wb.create_sheet("Pump Ledger")
    ws_sv = wb.create_sheet("Self Vehicle Balance")

    query = {} if financial_year == "ALL" else {"financial_year": financial_year}
    trips = (
        await db.brokerage_trips.find(query)
        .sort([("financial_year", 1), ("s_no", 1)])
        .to_list(length=5000)
    )

    headers_ledger = [
        "S.No",
        "Date",
        "Vehicle No.",
        "From",
        "To",
        "Transporter",
        "Operator",
        "Fair",
        "Mamul",
        "Advance",
        "Balance",
        "Adv Pay Date",
        "Hammali/TDS",
        "POD Status",
        "POD Date",
        "Net Balance",
        "Bal. Pay",
        "Gap",
        "Bal. Pay Date",
        "Remarks",
    ]
    ws_sp.append(headers_ledger)
    ws_op.append(headers_ledger)
    ws_margin.append(
        [
            "S.No",
            "Date",
            "Vehicle No.",
            "From",
            "To",
            "Transporter",
            "Operator",
            "Party Fair",
            "Party Mamul",
            "Op Fair",
            "Op Mamul",
            "Freight Diff",
            "Mamul Diff",
            "Gross Margin",
        ]
    )

    for idx, t in enumerate(trips, start=2):
        sp = t["party_billing"]
        op = t["operator_payable"]
        m = t["margin"]
        common = [
            t["s_no"],
            t["trip_date"],
            t["vehicle_no"],
            t["from_location"],
            t["to_location"],
            t["transporter_name"],
            t["operator_name"],
        ]
        ws_sp.append(
            common
            + [
                sp["fair"],
                sp["mamul"],
                sp["advance_total"],
                f"=H{idx}-I{idx}-J{idx}",
                sp.get("adv_pay_date") or "",
                sp["hammali_tds"],
                sp["pod_status"],
                sp.get("pod_date") or "",
                f"=K{idx}+M{idx}",
                sp["bal_pay"],
                f"=P{idx}-Q{idx}",
                sp.get("bal_pay_date") or "",
                sp.get("remarks") or "",
            ]
        )
        ws_op.append(
            common
            + [
                op["fair"],
                op["mamul"],
                op["advance_total"],
                f"=H{idx}-I{idx}-J{idx}",
                op.get("adv_pay_date") or "",
                op["hammali_tds"],
                op["pod_status"],
                op.get("pod_date") or "",
                f"=K{idx}+M{idx}",
                op["bal_pay"],
                f"=P{idx}-Q{idx}",
                op.get("bal_pay_date") or "",
                op.get("remarks") or "",
            ]
        )
        ws_margin.append(
            common
            + [
                sp["fair"],
                sp["mamul"],
                op["fair"],
                op["mamul"],
                f"=H{idx}-J{idx}",
                f"=K{idx}-I{idx}",
                f"=(H{idx}-I{idx})-(J{idx}-K{idx})",
            ]
        )

    _style_sheet(ws_sp, 1, [8, 9, 10, 11, 13, 16, 17, 18])
    _style_sheet(ws_op, 1, [8, 9, 10, 11, 13, 16, 17, 18])
    _style_sheet(ws_margin, 1, [8, 9, 10, 11, 12, 13, 14])

    # Own Fleet Trips
    ws_own.append(
        [
            "Vehicle No.",
            "S.No",
            "Date",
            "From",
            "To",
            "Transporter",
            "Fair",
            "Comi+Ext",
            "Advance",
            "Balance",
            "Dr Advance",
            "Uria",
            "Toll &Ext",
            "Trip Profit/loss",
            "Cycle",
        ]
    )
    own_trips = (
        await db.own_vehicle_trips.find(query)
        .sort([("vehicle_no", 1), ("s_no", 1)])
        .to_list(length=5000)
    )
    for idx, ot in enumerate(own_trips, start=2):
        ws_own.append(
            [
                ot["vehicle_no"],
                ot["s_no"],
                ot["trip_date"],
                ot["from_location"],
                ot["to_location"],
                ot["transporter_name"],
                ot["fair"],
                ot["comi_ext"],
                ot["advance"],
                f"=G{idx}-H{idx}-I{idx}",
                ot["dr_advance_total"],
                ot["uria"],
                ot["toll_ext"],
                f"=G{idx}-H{idx}-K{idx}-L{idx}-M{idx}",
                ot.get("cycle_label") or "",
            ]
        )
    _style_sheet(ws_own, 1, [7, 8, 9, 10, 11, 12, 13, 14])

    # Pump Ledger
    ws_pump.append(
        ["Pump", "Date", "Description", "Qty (L)", "Cred Pay", "Diesel", "Running Balance"]
    )
    pumps = {p["_id"]: p["name"] for p in await db.fuel_pumps.find({}).to_list(length=100)}
    txs = (
        await db.fuel_transactions.find({})
        .sort([("pump_id", 1), ("tx_date", 1), ("_id", 1)])
        .to_list(length=5000)
    )
    for tx in txs:
        ws_pump.append(
            [
                pumps.get(tx["pump_id"], "Pump"),
                tx["tx_date"],
                tx["description"],
                tx["quantity_liters"],
                tx["credit_amount"],
                tx["diesel_amount"],
                tx["running_balance"],
            ]
        )
    _style_sheet(ws_pump, 1, [4, 5, 6, 7])

    # Self Vehicle Balance
    ws_sv.append(
        [
            "S.No",
            "Date",
            "Vehicle No.",
            "From",
            "To",
            "Transporter",
            "Fair",
            "Comi+Ext",
            "Advance",
            "Balance",
            "Balance Rcd",
            "Receipt Date",
            "Difference",
            "Remarks",
            "Settled",
        ]
    )
    sv_rows = (
        await db.self_vehicle_balances.find({}).sort("s_no", 1).to_list(length=2000)
    )
    for idx, sv in enumerate(sv_rows, start=2):
        ws_sv.append(
            [
                sv["s_no"],
                sv["trip_date"],
                sv["vehicle_no"],
                sv["from_location"],
                sv["to_location"],
                sv["transporter_name"],
                sv["fair"],
                sv["comi_ext"],
                sv["advance"],
                f"=G{idx}-H{idx}-I{idx}",
                sv["balance_rcd"],
                sv.get("receipt_date") or "",
                f"=J{idx}-K{idx}",
                sv.get("remarks") or "",
                "Yes" if sv.get("is_settled") else "No",
            ]
        )
    _style_sheet(ws_sv, 1, [7, 8, 9, 10, 11, 13])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def _as_excel_date(val: Optional[str]) -> Any:
    """Convert ISO date string 'YYYY-MM-DD' into a Python date for Excel date cells."""
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return str(val)


def _write_tranche_cell(ws, row: int, col: int, tranches: List[dict], total: float) -> None:
    """Write '=a+b+...' when multiple advance tranches exist, else numeric total."""
    amounts = [float(t.get("amount", 0) or 0) for t in (tranches or []) if float(t.get("amount", 0) or 0) != 0]
    cell = ws.cell(row, col)
    if len(amounts) > 1:
        parts = [str(int(a) if a.is_integer() else round(a, 2)) for a in amounts]
        cell.value = "=" + "+".join(parts)
    else:
        cell.value = round(float(total or 0.0), 2)


async def export_buts_backup_bytes(
    db: AsyncIOMotorDatabase, financial_year: str = "2026-27"
) -> bytes:
    """Export live TBMS data in the exact 8-sheet BUTS 2026-27.xlsx template layout for safe round-trip backup."""
    wb = openpyxl.Workbook()
    ws_op = wb.active
    ws_op.title = "#OP"

    query = {} if financial_year == "ALL" else {"financial_year": financial_year}
    fy_label = "2026-27" if financial_year == "ALL" else financial_year

    trips = (
        await db.brokerage_trips.find(query)
        .sort([("financial_year", 1), ("s_no", 1)])
        .to_list(length=5000)
    )
    owned_comm_vehicles = (
        await db.vehicles.find({"ownership_type": "OWNED_COMMERCIAL"})
        .sort("vehicle_no", 1)
        .to_list(length=100)
    )
    all_owned_vehicles = (
        await db.vehicles.find({"ownership_type": {"$in": ["OWNED_COMMERCIAL", "OWNED_SUPPORT"]}})
        .sort([("ownership_type", 1), ("vehicle_no", 1)])
        .to_list(length=100)
    )

    # Order sheets cleanly like BUTS 2026-27.xlsx:
    # #OP, first own vehicle, Pump, remaining own vehicles, $SP, P&L sheets, Self Vehicle Balance
    first_own_no = owned_comm_vehicles[0]["vehicle_no"] if owned_comm_vehicles else None
    ws_own_map: Dict[str, Any] = {}
    if first_own_no:
        ws_own_map[first_own_no] = wb.create_sheet(first_own_no)
    ws_pump = wb.create_sheet("Pump")
    for v in owned_comm_vehicles[1:]:
        ws_own_map[v["vehicle_no"]] = wb.create_sheet(v["vehicle_no"])
    ws_sp = wb.create_sheet("$SP")
    ws_pnl_map: Dict[str, Any] = {}
    for v in owned_comm_vehicles:
        v_no = v["vehicle_no"]
        pnl_title = "P&L3628" if v_no == "MH04MR6328" else f"P&L{v_no[-4:]}"
        if pnl_title in wb.sheetnames:
            pnl_title = f"P&L_{v_no}"
        ws_pnl_map[v_no] = wb.create_sheet(pnl_title)
    ws_sv = wb.create_sheet("Self Vehicle Balance")

    # 1. #OP & $SP
    brok_headers = [
        "S.No",
        "Date",
        "Vehicle No.",
        "From ",
        "To",
        "Transporter",
        "Opreter",
        "Fair",
        "Mamul",
        "Advance",
        "Balance",
        "Adv Pay date",
        "Hammali/TDS",
        "POD Status",
        "POD Date",
        "Balance",
        "Bal. Pay",
        "Gap",
        "Bal. Pay date",
        "Remarks",
        "Difference",
    ]
    for col_idx, h in enumerate(brok_headers, start=1):
        ws_op.cell(2, col_idx, h)
        ws_sp.cell(2, col_idx, h)

    brok_last = max(3, len(trips) + 2)
    ws_op.cell(1, 6, f"='$SP'!H1-'#OP'!H1")
    for col_l, col_idx in [("H", 8), ("I", 9), ("J", 10), ("K", 11), ("M", 13), ("P", 16), ("Q", 17)]:
        ws_op.cell(1, col_idx, f"=SUBTOTAL(9,{col_l}3:{col_l}{brok_last})")
        ws_sp.cell(1, col_idx, f"=SUBTOTAL(9,{col_l}3:{col_l}{brok_last})")
    ws_op.cell(1, 18, "=P1-Q1")
    ws_sp.cell(1, 18, "=P1-Q1")
    ws_sp.cell(1, 19, "=P1-Q1")

    for r_idx, t in enumerate(trips, start=3):
        op = t["operator_payable"]
        sp = t["party_billing"]
        common = [
            t["s_no"],
            _as_excel_date(t.get("trip_date")),
            t["vehicle_no"],
            t["from_location"],
            t["to_location"],
            t["transporter_name"],
            t["operator_name"],
        ]
        for ws, side in ((ws_op, op), (ws_sp, sp)):
            for c_idx, val in enumerate(common, start=1):
                ws.cell(r_idx, c_idx, val)
            ws.cell(r_idx, 8, side["fair"])
            ws.cell(r_idx, 9, side["mamul"])
            _write_tranche_cell(ws, r_idx, 10, side.get("advance_tranches", []), side["advance_total"])
            ws.cell(r_idx, 11, f"=H{r_idx}-I{r_idx}-J{r_idx}")
            ws.cell(r_idx, 12, _as_excel_date(side.get("adv_pay_date")))
            ws.cell(r_idx, 13, side.get("hammali_tds", 0.0))
            ws.cell(r_idx, 14, side.get("pod_status", "Pending"))
            ws.cell(r_idx, 15, _as_excel_date(side.get("pod_date")))
            ws.cell(r_idx, 16, f"=K{r_idx}+M{r_idx}")
            ws.cell(r_idx, 17, side.get("bal_pay", 0.0))
            ws.cell(r_idx, 18, f"=P{r_idx}-Q{r_idx}")
            ws.cell(r_idx, 19, _as_excel_date(side.get("bal_pay_date")))
            ws.cell(r_idx, 20, side.get("remarks") or None)
            ws.cell(r_idx, 21, side.get("difference_note") or None)

    for ws in (ws_op, ws_sp):
        for r_idx in range(3, brok_last + 1):
            for dc in (2, 12, 15, 19):
                if isinstance(ws.cell(r_idx, dc).value, date):
                    ws.cell(r_idx, dc).number_format = "dd-mmm-yyyy"
        _style_sheet(ws, 2, [8, 9, 10, 11, 13, 16, 17, 18])

    # 2. Pump Sheet (A..F Ledger with BF + H..R Compliance Registry)
    pumps = await db.fuel_pumps.find({}).sort("name", 1).to_list(length=50)
    primary_pump = pumps[0] if pumps else None
    pump_name = primary_pump["name"] if primary_pump else "Hamsafer Indian Oil Pump"
    opening_bal = float(primary_pump.get("opening_balance", 0.0)) if primary_pump else 0.0
    pump_txs = (
        await db.fuel_transactions.find({"pump_id": primary_pump["_id"]})
        .sort([("tx_date", 1), ("created_at", 1), ("_id", 1)])
        .to_list(length=5000)
        if primary_pump
        else []
    )
    pump_last = max(4, len(pump_txs) + 3)
    ws_pump.cell(1, 1, pump_name)
    ws_pump.cell(1, 3, f"=SUBTOTAL(9,C4:C{pump_last})")
    ws_pump.cell(1, 4, f"=SUBTOTAL(9,D4:D{pump_last})")
    ws_pump.cell(1, 5, f"=SUBTOTAL(9,E4:E{pump_last})")
    ws_pump.cell(1, 6, "=D1-E1+F3")

    for col_idx, h in enumerate(["Date", "Description", "Qyt", "Amount", "Diesal", "Balance"], start=1):
        ws_pump.cell(2, col_idx, h)

    bf_date = _as_excel_date(f"{fy_label[:4]}-04-01") if fy_label[:4].isdigit() else date(2026, 4, 1)
    ws_pump.cell(3, 1, bf_date).number_format = "dd-mmm-yyyy"
    ws_pump.cell(3, 2, "BF")
    ws_pump.cell(3, 3, "-")
    ws_pump.cell(3, 4, "-")
    ws_pump.cell(3, 5, "-")
    ws_pump.cell(3, 6, round(opening_bal, 2))

    for r_idx, ptx in enumerate(pump_txs, start=4):
        c_dt = ws_pump.cell(r_idx, 1, _as_excel_date(ptx.get("tx_date")))
        if isinstance(c_dt.value, date):
            c_dt.number_format = "dd-mmm-yyyy"
        ws_pump.cell(r_idx, 2, ptx.get("description") or ptx.get("vehicle_no") or ptx.get("tx_type"))
        ws_pump.cell(r_idx, 3, round(float(ptx.get("quantity_liters", 0.0)), 2))
        ws_pump.cell(r_idx, 4, round(float(ptx.get("credit_amount", 0.0)), 2))
        ws_pump.cell(r_idx, 5, round(float(ptx.get("diesel_amount", 0.0)), 2))
        ws_pump.cell(r_idx, 6, f"=F{r_idx - 1}+D{r_idx}-E{r_idx}")

    # Right-side Compliance & Service Registry at H3:R*
    comp_headers = [
        "Vehicle No.",
        "Chassis No.",
        "Engine no.",
        "Insurance ",
        "Fitness ",
        "PUCC ",
        "N.P. ",
        "Permit ",
        "Tax",
        "Service KM",
        "Service Date",
    ]
    for offset, h in enumerate(comp_headers):
        cell = ws_pump.cell(3, 8 + offset, h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r_idx, veh in enumerate(all_owned_vehicles, start=4):
        comp = veh.get("compliance") or {}
        srv = veh.get("service") or {}
        is_support = veh.get("ownership_type") == "OWNED_SUPPORT"
        ws_pump.cell(r_idx, 8, veh["vehicle_no"])
        ws_pump.cell(r_idx, 9, veh.get("chassis_no") or None)
        ws_pump.cell(r_idx, 10, veh.get("engine_no") or None)
        ws_pump.cell(r_idx, 11, _as_excel_date(comp.get("insurance_expiry")))
        ws_pump.cell(r_idx, 12, _as_excel_date(comp.get("fitness_expiry")) or ("NA" if is_support else None))
        ws_pump.cell(r_idx, 13, _as_excel_date(comp.get("pucc_expiry")) or ("NA" if is_support else None))
        ws_pump.cell(r_idx, 14, _as_excel_date(comp.get("national_permit_expiry")) or ("NA" if is_support else None))
        ws_pump.cell(r_idx, 15, _as_excel_date(comp.get("permit_expiry")) or ("NA" if is_support else None))
        ws_pump.cell(r_idx, 16, _as_excel_date(comp.get("tax_expiry")) or ("NA" if is_support else None))
        ws_pump.cell(r_idx, 17, srv.get("last_service_km"))
        ws_pump.cell(r_idx, 18, _as_excel_date(srv.get("last_service_date")))
        for dc in range(11, 19):
            if dc != 17 and isinstance(ws_pump.cell(r_idx, dc).value, date):
                ws_pump.cell(r_idx, dc).number_format = "dd-mmm-yyyy"

    _style_sheet(ws_pump, 2, [3, 4, 5, 6, 17])

    # 3. Own-Vehicle Sheets + P&L Sheets
    own_headers = [
        "S.No",
        "Date",
        "From",
        "To",
        "Transporter",
        "Fair",
        "Comi+Ext",
        "Advance",
        "Balance",
        "Adv Pay date",
        "Start KM",
        "End KM",
        "Dr Advance",
        "Uria",
        "Toll &Ext",
        "Total KM",
        "KM*",
        "EMI",
        "Trip Profit/loss",
        "Trip ",
        "Driver +/-",
        "Notes",
    ]
    for veh in owned_comm_vehicles:
        v_no = veh["vehicle_no"]
        km_rate = float(veh.get("km_rate", 18.0) or 18.0)
        ws_v = ws_own_map[v_no]
        ws_pl = ws_pnl_map[v_no]

        v_query: dict = {"vehicle_no": v_no}
        if financial_year != "ALL":
            v_query["financial_year"] = financial_year

        v_trips = (
            await db.own_vehicle_trips.find(v_query)
            .sort([("financial_year", 1), ("s_no", 1)])
            .to_list(length=5000)
        )
        v_cycles = (
            await db.round_trip_cycles.find(v_query)
            .sort([("start_km", 1), ("created_at", 1), ("_id", 1)])
            .to_list(length=500)
        )
        v_expenses = (
            await db.vehicle_expenses.find(v_query)
            .sort([("expense_date", 1), ("created_at", 1), ("_id", 1)])
            .to_list(length=1000)
        )

        ws_v.cell(2, 1, v_no)
        ws_v.cell(2, 20, "Trip ")
        for col_idx, h in enumerate(own_headers, start=1):
            ws_v.cell(3, col_idx, h)

        trip_id_to_row: Dict[ObjectId, int] = {}
        trip_dates_by_row: List[Tuple[int, str]] = []
        for r_idx, ot in enumerate(v_trips, start=4):
            trip_id_to_row[ot["_id"]] = r_idx
            trip_dates_by_row.append((r_idx, ot["trip_date"]))
            ws_v.cell(r_idx, 1, ot["s_no"])
            c_td = ws_v.cell(r_idx, 2, _as_excel_date(ot.get("trip_date")))
            if isinstance(c_td.value, date):
                c_td.number_format = "dd-mmm-yyyy"
            ws_v.cell(r_idx, 3, ot["from_location"])
            ws_v.cell(r_idx, 4, ot["to_location"])
            ws_v.cell(r_idx, 5, ot["transporter_name"])
            ws_v.cell(r_idx, 6, round(float(ot["fair"]), 2))
            ws_v.cell(r_idx, 7, round(float(ot["comi_ext"]), 2))
            ws_v.cell(r_idx, 8, round(float(ot["advance"]), 2))
            ws_v.cell(r_idx, 9, f"=F{r_idx}-G{r_idx}-H{r_idx}")
            c_ad = ws_v.cell(r_idx, 10, _as_excel_date(ot.get("adv_pay_date")))
            if isinstance(c_ad.value, date):
                c_ad.number_format = "dd-mmm-yyyy"
            _write_tranche_cell(
                ws_v, r_idx, 13, ot.get("dr_advance_tranches", []), ot["dr_advance_total"]
            )
            ws_v.cell(r_idx, 14, round(float(ot["uria"]), 2))
            ws_v.cell(r_idx, 15, round(float(ot["toll_ext"]), 2))
            ws_v.cell(r_idx, 16, f"=L{r_idx}-K{r_idx}")
            ws_v.cell(r_idx, 17, f"=P{r_idx}*{int(km_rate) if km_rate.is_integer() else km_rate}")
            ws_v.cell(r_idx, 19, f"=F{r_idx}-G{r_idx}-M{r_idx}-N{r_idx}-O{r_idx}")

        # Place EMIs (col R) on matching/nearest free trip rows
        used_emi_rows: set[int] = set()
        used_u_rows: set[int] = set()
        emis = [e for e in v_expenses if e.get("category") == "EMI"]
        overheads = [e for e in v_expenses if e.get("category") != "EMI"]

        def _pick_row_for_date(target_iso: str, used: set[int]) -> Optional[int]:
            exact = [r for r, d in trip_dates_by_row if d == target_iso and r not in used]
            if exact:
                return exact[0]
            avail = [(abs((date.fromisoformat(d[:10]) - date.fromisoformat(target_iso[:10])).days), r) for r, d in trip_dates_by_row if r not in used]
            if avail:
                avail.sort()
                return avail[0][1]
            return None

        for em in emis:
            target_r = _pick_row_for_date(em["expense_date"], used_emi_rows)
            if target_r is not None:
                ws_v.cell(target_r, 18, round(float(em["amount"]), 2))
                used_emi_rows.add(target_r)

        # Place overheads first on matching/nearest rows so Driver +/- formulas never collide with them
        for ovh in overheads:
            target_r = _pick_row_for_date(ovh["expense_date"], used_u_rows)
            if target_r is not None:
                ws_v.cell(target_r, 21, round(float(ovh["amount"]), 2))
                ws_v.cell(target_r, 22, ovh.get("description") or ovh.get("category"))
                used_u_rows.add(target_r)

        # Place Round-Trip Cycles: Start/End KM, merged col T spans, and Driver +/- formula in col U
        for cyc in v_cycles:
            rows_in_cyc = sorted(trip_id_to_row[tid] for tid in cyc.get("trip_ids", []) if tid in trip_id_to_row)
            if not rows_in_cyc:
                continue
            r1, r2 = rows_in_cyc[0], rows_in_cyc[-1]
            ws_v.cell(r1, 11, int(cyc["start_km"]))
            for rr in range(r1, r2 + 1):
                if rr > r1 and ws_v.cell(rr, 11).value is None:
                    ws_v.cell(rr, 11, int(cyc["start_km"]))
                if ws_v.cell(rr, 12).value is None:
                    ws_v.cell(rr, 12, int(cyc["start_km"]) if rr < r2 else int(cyc["end_km"]))
            ws_v.cell(r2, 12, int(cyc["end_km"]))

            # Ensure row r2 puts all cycle KM onto r2 cleanly when r1==r2 or chained trips
            ws_v.cell(r2, 11, int(cyc["start_km"]))
            ws_v.cell(r2, 12, int(cyc["end_km"]))
            for rr in range(r1, r2):
                ws_v.cell(rr, 11, int(cyc["start_km"]))
                ws_v.cell(rr, 12, int(cyc["start_km"]))

            ws_v.cell(r1, 20, cyc["cycle_label"])
            if r2 > r1:
                ws_v.merge_cells(start_row=r1, start_column=20, end_row=r2, end_column=20)

            diesel_d = round(float(cyc.get("diesel_deduction", 0.0)), 2)
            bhatta_b = round(float(cyc.get("adjustment_amount", 0.0)), 2)
            if diesel_d != 0 or bhatta_b != 0:
                u_candidates = [rr for rr in reversed(range(r1, r2 + 1)) if rr not in used_u_rows]
                u_row = u_candidates[0] if u_candidates else r2
                used_u_rows.add(u_row)
                # Ensure u_row carries the cycle's Start->End KM so =Q{u_row} evaluates cleanly
                if u_row != r2:
                    ws_v.cell(u_row, 11, int(cyc["start_km"]))
                    ws_v.cell(u_row, 12, int(cyc["end_km"]))
                    ws_v.cell(r2, 11, int(cyc["end_km"]))
                    ws_v.cell(r2, 12, int(cyc["end_km"]))
                d_str = str(int(diesel_d) if diesel_d.is_integer() else diesel_d)
                b_str = str(int(abs(bhatta_b)) if abs(bhatta_b).is_integer() else abs(bhatta_b))
                b_sign = "+" if bhatta_b >= 0 else "-"
                ws_v.cell(u_row, 21, f"=Q{u_row}-{d_str}{b_sign}{b_str}")
                if cyc.get("settlement_note") and ws_v.cell(u_row, 22).value is None:
                    ws_v.cell(u_row, 22, cyc["settlement_note"])

        v_last = max(4, len(v_trips) + 3)
        for col_l, col_idx in [
            ("F", 6), ("G", 7), ("H", 8), ("I", 9),
            ("M", 13), ("N", 14), ("O", 15),
            ("R", 18), ("S", 19), ("U", 21),
        ]:
            ws_v.cell(1, col_idx, f"=SUBTOTAL(9,{col_l}4:{col_l}{v_last})")
        ws_v.cell(1, 20, "=S1-R1-U1")
        _style_sheet(ws_v, 3, [6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21])

        # Build corresponding P&L sheet (with 2025-26 baseline row 2 when present!)
        baseline = await db.vehicle_fy_baselines.find_one(
            {"vehicle_no": v_no, "financial_year": "2025-26"}
        )
        ws_pl.cell(1, 1, v_no)
        ws_pl.cell(1, 3, "Till today")
        ws_pl.cell(2, 3, "2025-26")
        ws_pl.cell(3, 3, fy_label)
        ws_pl.cell(1, 16, "Total EMI Pay")
        if baseline:
            ws_pl.cell(2, 6, round(float(baseline.get("fair_total", 0.0)), 2))
            ws_pl.cell(2, 7, round(float(baseline.get("comi_ext_total", 0.0)), 2))
            ws_pl.cell(2, 8, round(float(baseline.get("advance_total", 0.0)), 2))
            ws_pl.cell(2, 9, round(float(baseline.get("balance_total", 0.0)), 2))
            ws_pl.cell(2, 10, round(float(baseline.get("dr_advance_total", 0.0)), 2))
            ws_pl.cell(2, 11, round(float(baseline.get("uria_total", 0.0)), 2))
            ws_pl.cell(2, 12, round(float(baseline.get("toll_ext_total", 0.0)), 2))
            ws_pl.cell(2, 13, round(float(baseline.get("emi_total", 0.0)), 2))
            ws_pl.cell(2, 15, round(float(baseline.get("driver_plus_minus_total", 0.0)) + float(baseline.get("overheads_total", 0.0)), 2))
            ws_pl.cell(2, 14, "=F2-G2-J2-K2-L2-M2-O2")
            ws_pl.cell(2, 16, int(baseline.get("emi_count", 0)))
        else:
            for c_idx in range(6, 16):
                ws_pl.cell(2, c_idx, 0)

        pnl_last = max(5, len(v_trips) + 4)
        pnl_headers = [
            ("S.No", "A"), ("Date", "B"), ("From", "C"), ("To", "D"), ("Transporter", "E"),
            ("Fair", "F"), ("Comi+Ext", "G"), ("Advance", "H"), ("Balance", "I"),
            ("Dr Advance", "M"), ("Uria", "N"), ("Toll &Ext", "O"),
            ("EMI", "R"), ("Trip Profit/loss", "S"), ("Driver +/-", "U"),
        ]
        for pl_col_idx, (h_txt, src_col_l) in enumerate(pnl_headers, start=1):
            ws_pl.cell(4, pl_col_idx, f"={v_no}!{src_col_l}3")
        for idx_t in range(len(v_trips)):
            src_r = 4 + idx_t
            dst_r = 5 + idx_t
            for pl_col_idx, (_, src_col_l) in enumerate(pnl_headers, start=1):
                ws_pl.cell(dst_r, pl_col_idx, f"={v_no}!{src_col_l}{src_r}")
        for pl_col_l, col_idx in [("F", 6), ("G", 7), ("H", 8), ("I", 9), ("J", 10), ("K", 11), ("L", 12), ("M", 13), ("O", 15)]:
            ws_pl.cell(3, col_idx, f"=SUBTOTAL(9,{pl_col_l}5:{pl_col_l}{pnl_last})")
            ws_pl.cell(1, col_idx, f"={pl_col_l}2+{pl_col_l}3")
        ws_pl.cell(3, 14, "=F3-G3-J3-K3-L3-M3-O3")
        ws_pl.cell(1, 14, "=N2+N3")
        _style_sheet(ws_pl, 4, [6, 7, 8, 9, 10, 11, 12, 13, 14, 15])

    # 4. Self Vehicle Balance (A..O, Row 1 SUBTOTAL + Row 2 Headers + Row 3+ Data)
    sv_headers = [
        "S.No",
        "Date",
        "Vehicle No.",
        "From",
        "To",
        "Transporter",
        "Fair",
        "Comi+Ext",
        "Advance",
        "Balance",
        "Adv Pay date",
        "Balance Rcd",
        "Date",
        "Diffrence",
        "Remarks",
    ]
    for col_idx, h in enumerate(sv_headers, start=1):
        ws_sv.cell(2, col_idx, h)

    sv_rows = (
        await db.self_vehicle_balances.find({})
        .sort([("trip_date", 1), ("s_no", 1), ("_id", 1)])
        .to_list(length=2000)
    )
    sv_last = max(3, len(sv_rows) + 2)
    for col_l, col_idx in [("G", 7), ("H", 8), ("I", 9), ("J", 10), ("L", 12)]:
        ws_sv.cell(1, col_idx, f"=SUBTOTAL(9,{col_l}3:{col_l}{sv_last})")
    ws_sv.cell(1, 14, "=J1-L1")

    for r_idx, sv in enumerate(sv_rows, start=3):
        ws_sv.cell(r_idx, 1, sv["s_no"])
        c_td = ws_sv.cell(r_idx, 2, _as_excel_date(sv.get("trip_date")))
        if isinstance(c_td.value, date):
            c_td.number_format = "dd-mmm-yyyy"
        ws_sv.cell(r_idx, 3, sv["vehicle_no"])
        ws_sv.cell(r_idx, 4, sv["from_location"])
        ws_sv.cell(r_idx, 5, sv["to_location"])
        ws_sv.cell(r_idx, 6, sv["transporter_name"])
        ws_sv.cell(r_idx, 7, round(float(sv["fair"]), 2))
        ws_sv.cell(r_idx, 8, round(float(sv["comi_ext"]), 2))
        ws_sv.cell(r_idx, 9, round(float(sv["advance"]), 2))
        ws_sv.cell(r_idx, 10, f"=G{r_idx}-H{r_idx}-I{r_idx}")
        c_ad = ws_sv.cell(r_idx, 11, _as_excel_date(sv.get("adv_pay_date")))
        if isinstance(c_ad.value, date):
            c_ad.number_format = "dd-mmm-yyyy"
        ws_sv.cell(r_idx, 12, round(float(sv["balance_rcd"]), 2))
        c_rd = ws_sv.cell(r_idx, 13, _as_excel_date(sv.get("receipt_date")))
        if isinstance(c_rd.value, date):
            c_rd.number_format = "dd-mmm-yyyy"
        ws_sv.cell(r_idx, 14, f"=J{r_idx}-L{r_idx}")
        ws_sv.cell(r_idx, 15, sv.get("remarks") or ("Cammistion" if sv.get("is_settled") and sv["difference"] > 0 else None))

    _style_sheet(ws_sv, 2, [7, 8, 9, 10, 12, 14])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def export_driver_report_bytes(report: dict) -> bytes:
    """Export Monthly Summary and Trip-Based Driver Report into a 2-sheet Excel workbook."""
    wb = openpyxl.Workbook()
    ws_m = wb.active
    ws_m.title = "Monthly Driver Report"
    ws_t = wb.create_sheet("Trip-Based Driver Report")

    ws_m.append(
        [
            "Month",
            "Vehicle No.",
            "Driver Name",
            "Driver Phone",
            "Monthly Salary",
            "Trips",
            "Cycles",
            "Total KM",
            "KM* Allowance",
            "Dr Advance",
            "Uria",
            "Toll & Ext",
            "Diesel Deduction",
            "Bhatta / Adj",
            "Driver +/- Settlement",
            "Paid Amount",
            "Pending Settlement",
        ]
    )
    for m in report.get("monthly_rows", []):
        ws_m.append(
            [
                m["month_label"],
                m["vehicle_no"],
                m["driver_name"],
                m.get("driver_phone") or "",
                m.get("monthly_salary", 0.0),
                m["trip_count"],
                m["cycle_count"],
                m["total_km"],
                m["km_amount"],
                m["dr_advance_total"],
                m["uria_total"],
                m["toll_ext_total"],
                m["diesel_deduction"],
                m["adjustment_amount"],
                m["driver_settlement_amount"],
                m["paid_amount"],
                m["pending_amount"],
            ]
        )
    _style_sheet(ws_m, 1, [5, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17])

    ws_t.append(
        [
            "S.No",
            "Trip Date",
            "Month",
            "Vehicle No.",
            "Driver Name",
            "From",
            "To",
            "Transporter",
            "Dr Advance",
            "Uria",
            "Toll & Ext",
            "Cycle",
            "Cycle KM",
            "KM*",
            "Cycle Diesel",
            "Cycle Bhatta",
            "Driver +/-",
            "Settlement Note",
            "Paid Amount",
        ]
    )
    for tr in report.get("trip_rows", []):
        ws_t.append(
            [
                tr["s_no"],
                _as_excel_date(str(tr["trip_date"])),
                tr["month"],
                tr["vehicle_no"],
                tr["driver_name"],
                tr["from_location"],
                tr["to_location"],
                tr["transporter_name"],
                tr["dr_advance_total"],
                tr["uria"],
                tr["toll_ext"],
                tr.get("cycle_label") or "",
                tr.get("cycle_total_km", 0),
                tr.get("cycle_km_amount", 0.0),
                tr.get("cycle_diesel_deduction", 0.0),
                tr.get("cycle_adjustment_amount", 0.0),
                tr.get("cycle_driver_settlement") if tr.get("cycle_driver_settlement") is not None else "",
                tr.get("settlement_note") or "",
                tr.get("paid_amount") if tr.get("paid_amount") is not None else "",
            ]
        )
    _style_sheet(ws_t, 1, [9, 10, 11, 13, 14, 15, 16, 17, 19])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def build_filtered_table_excel(
    sheet_title: str,
    headers: List[str],
    rows: List[List[Any]],
    num_cols: Optional[List[int]] = None,
    totals_row: Optional[List[Any]] = None,
) -> bytes:
    """Export any filtered manager table into a formatted single-sheet Excel workbook."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = re.sub(r"[\\/*?:\[\]]", "_", sheet_title)[:31] or "Export"
    ws.append(headers)
    for row in rows:
        ws.append(row)
    if totals_row:
        ws.append(totals_row)
        r_idx = ws.max_row
        for cell in ws[r_idx]:
            cell.fill = TOTAL_FILL
            cell.font = TOTAL_FONT
    _style_sheet(ws, 1, num_cols)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()
