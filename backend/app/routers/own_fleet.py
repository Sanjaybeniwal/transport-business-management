"""Own-Fleet Trip Ledger, Expenses, Baselines, Driver Reports & Vehicle P&L APIs."""

from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.own_fleet import (
    AddDrAdvanceRequest,
    DrAdvanceTranche,
    DriverMonthlyRow,
    DriverReportResponse,
    DriverReportSummary,
    DriverTripRow,
    OwnTripCreate,
    OwnTripOut,
    OwnTripUpdate,
    PnLSummaryBlock,
    VehicleBaselineOut,
    VehicleBaselineUpsert,
    VehicleExpenseCreate,
    VehicleExpenseOut,
    VehiclePnLResponse,
    compute_own_trip_fields,
    serialize_baseline,
    serialize_expense,
    serialize_own_trip,
)

router = APIRouter(prefix="/own-fleet", tags=["Own Fleet & P&L"])


async def _resolve_vehicle(
    db: AsyncIOMotorDatabase, vehicle_no: str
) -> tuple[Optional[ObjectId], str, float, Optional[float]]:
    clean = " ".join(vehicle_no.strip().split()).upper().replace(" ", "")
    v = await db.vehicles.find_one({"vehicle_no": clean})
    if v:
        return (
            v["_id"],
            clean,
            float(v.get("km_rate") or 18.0),
            float(v["monthly_emi"]) if v.get("monthly_emi") else None,
        )
    return None, clean, 18.0, None


async def _resolve_transporter(
    db: AsyncIOMotorDatabase, tid: Optional[str], tname: Optional[str]
) -> tuple[Optional[ObjectId], str]:
    if tid:
        try:
            oid = ObjectId(tid)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid transporter_id",
            )
        p = await db.parties.find_one({"_id": oid})
        if not p:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Transporter not found"
            )
        return oid, p["name"]
    if tname and tname.strip():
        cleaned = " ".join(tname.strip().split())
        existing = await db.parties.find_one({"name": cleaned})
        return (existing["_id"], existing["name"]) if existing else (None, cleaned)
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Transporter name or ID is required",
    )


async def _next_own_s_no(
    db: AsyncIOMotorDatabase, vehicle_no: str, financial_year: str
) -> int:
    last = (
        await db.own_vehicle_trips.find(
            {"vehicle_no": vehicle_no, "financial_year": financial_year}
        )
        .sort("s_no", -1)
        .limit(1)
        .to_list(length=1)
    )
    return (last[0]["s_no"] + 1) if last else 1


# ---------------------------------------------------------------------------
# Own-Vehicle Trips
# ---------------------------------------------------------------------------


@router.get("/trips", response_model=List[OwnTripOut])
async def list_own_trips(
    vehicle_no: Optional[str] = None,
    financial_year: Optional[str] = Query(default="2026-27"),
    search: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[OwnTripOut]:
    """List owned-vehicle trips."""
    query: dict = {}
    if vehicle_no:
        query["vehicle_no"] = vehicle_no.strip().upper().replace(" ", "")
    if financial_year and financial_year != "ALL":
        query["financial_year"] = financial_year
    if search and search.strip():
        term = search.strip()
        or_clauses = [
            {"from_location": {"$regex": term, "$options": "i"}},
            {"to_location": {"$regex": term, "$options": "i"}},
            {"transporter_name": {"$regex": term, "$options": "i"}},
            {"vehicle_no": {"$regex": term, "$options": "i"}},
            {"cycle_label": {"$regex": term, "$options": "i"}},
            {"trip_date": {"$regex": term, "$options": "i"}},
        ]
        if term.isdigit():
            or_clauses.append({"s_no": int(term)})
        query["$or"] = or_clauses
    docs = (
        await db.own_vehicle_trips.find(query)
        .sort([("trip_date", -1), ("s_no", -1), ("_id", -1)])
        .to_list(length=2000)
    )
    return [serialize_own_trip(d) for d in docs]


@router.post("/trips", response_model=OwnTripOut, status_code=status.HTTP_201_CREATED)
async def create_own_trip(
    payload: OwnTripCreate,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> OwnTripOut:
    """Create a trip for an owned vehicle."""
    v_id, v_no, _, _ = await _resolve_vehicle(db, payload.vehicle_no)
    t_id, t_name = await _resolve_transporter(
        db, payload.transporter_id, payload.transporter_name
    )
    s_no = payload.s_no or await _next_own_s_no(db, v_no, payload.financial_year)

    calc = compute_own_trip_fields(
        payload.fair,
        payload.comi_ext,
        payload.advance,
        payload.dr_advance_tranches,
        payload.uria,
        payload.toll_ext,
    )
    now = datetime.now(timezone.utc)
    doc = {
        "vehicle_id": v_id,
        "vehicle_no": v_no,
        "financial_year": payload.financial_year,
        "s_no": s_no,
        "trip_date": payload.trip_date.isoformat(),
        "from_location": payload.from_location,
        "to_location": payload.to_location,
        "transporter_id": t_id,
        "transporter_name": t_name,
        "adv_pay_date": payload.adv_pay_date.isoformat()
        if payload.adv_pay_date
        else None,
        **calc,
        "round_trip_cycle_id": None,
        "cycle_label": None,
        "created_by": current_user["_id"],
        "updated_by": current_user["_id"],
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.own_vehicle_trips.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Trip S.No {s_no} already exists for {v_no} ({payload.financial_year})",
        )
    created = await db.own_vehicle_trips.find_one({"_id": res.inserted_id})
    return serialize_own_trip(created)


@router.patch("/trips/{trip_id}", response_model=OwnTripOut)
async def update_own_trip(
    trip_id: str,
    payload: OwnTripUpdate,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> OwnTripOut:
    """Update an owned-vehicle trip and recalculate Balance & Trip Profit/loss."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    existing = await db.own_vehicle_trips.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    updates: dict = {}
    if payload.trip_date is not None:
        updates["trip_date"] = payload.trip_date.isoformat()
    if payload.from_location is not None:
        updates["from_location"] = " ".join(payload.from_location.strip().split())
    if payload.to_location is not None:
        updates["to_location"] = " ".join(payload.to_location.strip().split())
    if payload.transporter_id is not None or payload.transporter_name is not None:
        t_id, t_name = await _resolve_transporter(
            db, payload.transporter_id, payload.transporter_name
        )
        updates["transporter_id"] = t_id
        updates["transporter_name"] = t_name
    if payload.adv_pay_date is not None:
        updates["adv_pay_date"] = payload.adv_pay_date.isoformat()

    existing_tranches = [
        DrAdvanceTranche(**t) for t in existing.get("dr_advance_tranches", [])
    ]
    calc = compute_own_trip_fields(
        payload.fair if payload.fair is not None else existing["fair"],
        payload.comi_ext if payload.comi_ext is not None else existing["comi_ext"],
        payload.advance if payload.advance is not None else existing["advance"],
        payload.dr_advance_tranches
        if payload.dr_advance_tranches is not None
        else existing_tranches,
        payload.uria if payload.uria is not None else existing["uria"],
        payload.toll_ext if payload.toll_ext is not None else existing["toll_ext"],
    )
    updates.update(calc)
    updates["updated_by"] = current_user["_id"]
    updates["updated_at"] = datetime.now(timezone.utc)

    updated = await db.own_vehicle_trips.find_one_and_update(
        {"_id": oid}, {"$set": updates}, return_document=True
    )
    return serialize_own_trip(updated)


@router.post("/trips/{trip_id}/dr-advances", response_model=OwnTripOut)
async def add_dr_advance(
    trip_id: str,
    payload: AddDrAdvanceRequest,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> OwnTripOut:
    """Append a driver advance tranche and recalculate Trip Profit/loss."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    existing = await db.own_vehicle_trips.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    tranches = [DrAdvanceTranche(**t) for t in existing.get("dr_advance_tranches", [])]
    tranches.append(
        DrAdvanceTranche(
            amount=payload.amount, pay_date=payload.pay_date, notes=payload.notes
        )
    )
    calc = compute_own_trip_fields(
        existing["fair"],
        existing["comi_ext"],
        existing["advance"],
        tranches,
        existing["uria"],
        existing["toll_ext"],
    )
    updated = await db.own_vehicle_trips.find_one_and_update(
        {"_id": oid},
        {
            "$set": {
                **calc,
                "updated_by": current_user["_id"],
                "updated_at": datetime.now(timezone.utc),
            }
        },
        return_document=True,
    )
    return serialize_own_trip(updated)


@router.delete("/trips/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_own_trip(
    trip_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete an owned-vehicle trip."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")
    res = await db.own_vehicle_trips.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")


# ---------------------------------------------------------------------------
# Vehicle Expenses (EMI & Overheads)
# ---------------------------------------------------------------------------


@router.get("/expenses", response_model=List[VehicleExpenseOut])
async def list_expenses(
    vehicle_no: Optional[str] = None,
    financial_year: Optional[str] = Query(default="2026-27"),
    search: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[VehicleExpenseOut]:
    """List EMI and overhead expenses for owned vehicles."""
    query: dict = {}
    if vehicle_no:
        query["vehicle_no"] = vehicle_no.strip().upper().replace(" ", "")
    if financial_year and financial_year != "ALL":
        query["financial_year"] = financial_year
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"category": {"$regex": term, "$options": "i"}},
            {"description": {"$regex": term, "$options": "i"}},
            {"vehicle_no": {"$regex": term, "$options": "i"}},
            {"expense_date": {"$regex": term, "$options": "i"}},
        ]
    docs = (
        await db.vehicle_expenses.find(query)
        .sort([("expense_date", -1), ("created_at", -1), ("_id", -1)])
        .to_list(length=1000)
    )
    return [serialize_expense(d) for d in docs]


@router.post("/expenses", response_model=VehicleExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: VehicleExpenseCreate,
    current_user: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehicleExpenseOut:
    """Record an EMI or vehicle overhead expense (Insurance, GPS, Service, Repair, etc.)."""
    v_id, v_no, _, _ = await _resolve_vehicle(db, payload.vehicle_no)
    now = datetime.now(timezone.utc)
    doc = {
        "vehicle_id": v_id,
        "vehicle_no": v_no,
        "financial_year": payload.financial_year,
        "expense_date": payload.expense_date.isoformat(),
        "category": payload.category,
        "description": payload.description.strip(),
        "amount": round(float(payload.amount), 2),
        "created_by": current_user["_id"],
        "created_at": now,
    }
    res = await db.vehicle_expenses.insert_one(doc)
    created = await db.vehicle_expenses.find_one({"_id": res.inserted_id})
    return serialize_expense(created)


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: str,
    _: dict = Depends(require_roles("admin", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a vehicle expense."""
    try:
        oid = ObjectId(expense_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid expense id")
    res = await db.vehicle_expenses.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")


# ---------------------------------------------------------------------------
# FY Opening Baselines & Vehicle-Wise P&L
# ---------------------------------------------------------------------------


@router.get("/baselines", response_model=List[VehicleBaselineOut])
async def list_baselines(
    vehicle_no: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[VehicleBaselineOut]:
    """List prior-FY opening P&L baselines."""
    query: dict = {}
    if vehicle_no:
        query["vehicle_no"] = vehicle_no.strip().upper().replace(" ", "")
    docs = (
        await db.vehicle_fy_baselines.find(query)
        .sort([("vehicle_no", 1), ("financial_year", 1)])
        .to_list(length=200)
    )
    return [serialize_baseline(d) for d in docs]


@router.put("/baselines", response_model=VehicleBaselineOut)
async def upsert_baseline(
    payload: VehicleBaselineUpsert,
    _: dict = Depends(require_roles("admin", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehicleBaselineOut:
    """Create or update a carried-forward FY P&L baseline."""
    v_id, v_no, _, _ = await _resolve_vehicle(db, payload.vehicle_no)
    net_pl = round(
        payload.fair_total
        - payload.comi_ext_total
        - payload.dr_advance_total
        - payload.uria_total
        - payload.toll_ext_total
        - payload.emi_total
        - payload.driver_plus_minus_total
        - payload.overheads_total,
        2,
    )
    doc = {
        "vehicle_id": v_id,
        "vehicle_no": v_no,
        "financial_year": payload.financial_year,
        "fair_total": round(payload.fair_total, 2),
        "comi_ext_total": round(payload.comi_ext_total, 2),
        "advance_total": round(payload.advance_total, 2),
        "balance_total": round(payload.balance_total, 2),
        "dr_advance_total": round(payload.dr_advance_total, 2),
        "uria_total": round(payload.uria_total, 2),
        "toll_ext_total": round(payload.toll_ext_total, 2),
        "emi_total": round(payload.emi_total, 2),
        "emi_count": int(payload.emi_count),
        "driver_plus_minus_total": round(payload.driver_plus_minus_total, 2),
        "overheads_total": round(payload.overheads_total, 2),
        "net_profit_loss": net_pl,
        "updated_at": datetime.now(timezone.utc),
    }
    updated = await db.vehicle_fy_baselines.find_one_and_update(
        {"vehicle_no": v_no, "financial_year": payload.financial_year},
        {"$set": doc},
        upsert=True,
        return_document=True,
    )
    return serialize_baseline(updated)


@router.get("/pnl", response_model=VehiclePnLResponse)
async def get_vehicle_pnl(
    vehicle_no: str,
    financial_year: str = Query(default="2026-27"),
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehiclePnLResponse:
    """Compute Vehicle-Wise P&L combining FY baselines, live trips, cycles, EMIs & overheads."""
    _, v_no, km_rate, monthly_emi = await _resolve_vehicle(db, vehicle_no)

    trips = await db.own_vehicle_trips.find({"vehicle_no": v_no}).to_list(length=5000)
    cycles = await db.round_trip_cycles.find({"vehicle_no": v_no}).to_list(length=1000)
    expenses = await db.vehicle_expenses.find({"vehicle_no": v_no}).to_list(length=2000)
    baselines = await db.vehicle_fy_baselines.find({"vehicle_no": v_no}).to_list(length=50)

    # Infer monthly EMI from first EMI expense if vehicle master doesn't specify one
    if monthly_emi is None:
        emi_exp = next((e for e in expenses if e.get("category") == "EMI"), None)
        if emi_exp and emi_exp.get("amount"):
            monthly_emi = float(emi_exp["amount"])

    fy_set = (
        {financial_year}
        | {t["financial_year"] for t in trips}
        | {c["financial_year"] for c in cycles}
        | {e["financial_year"] for e in expenses}
        | {b["financial_year"] for b in baselines}
    )

    expense_breakdown: Dict[str, float] = defaultdict(float)
    for e in expenses:
        if financial_year == "TILL_TODAY" or e["financial_year"] == financial_year:
            expense_breakdown[e["category"]] = round(
                expense_breakdown[e["category"]] + float(e["amount"]), 2
            )

    def _build_block(fy_label: str) -> PnLSummaryBlock:
        b = PnLSummaryBlock(label=fy_label)
        base_emi_count = 0
        for base in baselines:
            if base["financial_year"] == fy_label:
                b.fair_total += base["fair_total"]
                b.comi_ext_total += base["comi_ext_total"]
                b.advance_total += base["advance_total"]
                b.balance_total += base["balance_total"]
                b.dr_advance_total += base["dr_advance_total"]
                b.uria_total += base["uria_total"]
                b.toll_ext_total += base["toll_ext_total"]
                b.emi_total += base["emi_total"]
                base_emi_count += int(base.get("emi_count", 0))
                b.driver_plus_minus_total += base["driver_plus_minus_total"]
                b.overheads_total += base.get("overheads_total", 0.0)

        for t in trips:
            if t["financial_year"] == fy_label:
                b.trip_count += 1
                b.fair_total += t["fair"]
                b.comi_ext_total += t["comi_ext"]
                b.advance_total += t["advance"]
                b.balance_total += t["balance"]
                b.dr_advance_total += t["dr_advance_total"]
                b.uria_total += t["uria"]
                b.toll_ext_total += t["toll_ext"]

        for c in cycles:
            if c["financial_year"] == fy_label:
                b.driver_plus_minus_total += c["driver_settlement_amount"]

        live_emi = 0.0
        for e in expenses:
            if e["financial_year"] == fy_label:
                if e["category"] == "EMI":
                    live_emi += e["amount"]
                    b.emi_total += e["amount"]
                else:
                    b.overheads_total += e["amount"]

        b.trip_profit_loss_total = round(
            b.fair_total
            - b.comi_ext_total
            - b.dr_advance_total
            - b.uria_total
            - b.toll_ext_total,
            2,
        )
        live_emi_count = round(live_emi / monthly_emi, 2) if monthly_emi else 0.0
        b.emi_count = round(base_emi_count + live_emi_count, 2)
        b.net_profit_loss = round(
            b.trip_profit_loss_total
            - b.emi_total
            - b.driver_plus_minus_total
            - b.overheads_total,
            2,
        )
        for field in (
            "fair_total",
            "comi_ext_total",
            "advance_total",
            "balance_total",
            "dr_advance_total",
            "uria_total",
            "toll_ext_total",
            "emi_total",
            "driver_plus_minus_total",
            "overheads_total",
        ):
            setattr(b, field, round(getattr(b, field), 2))
        return b

    by_fy = [_build_block(f) for f in sorted(fy_set) if f != "TILL_TODAY"]

    till = PnLSummaryBlock(label="Till Today")
    for block in by_fy:
        till.trip_count += block.trip_count
        till.fair_total = round(till.fair_total + block.fair_total, 2)
        till.comi_ext_total = round(till.comi_ext_total + block.comi_ext_total, 2)
        till.advance_total = round(till.advance_total + block.advance_total, 2)
        till.balance_total = round(till.balance_total + block.balance_total, 2)
        till.dr_advance_total = round(till.dr_advance_total + block.dr_advance_total, 2)
        till.uria_total = round(till.uria_total + block.uria_total, 2)
        till.toll_ext_total = round(till.toll_ext_total + block.toll_ext_total, 2)
        till.trip_profit_loss_total = round(
            till.trip_profit_loss_total + block.trip_profit_loss_total, 2
        )
        till.emi_total = round(till.emi_total + block.emi_total, 2)
        till.emi_count = round(till.emi_count + block.emi_count, 2)
        till.driver_plus_minus_total = round(
            till.driver_plus_minus_total + block.driver_plus_minus_total, 2
        )
        till.overheads_total = round(till.overheads_total + block.overheads_total, 2)
        till.net_profit_loss = round(till.net_profit_loss + block.net_profit_loss, 2)

    selected = (
        till
        if financial_year == "TILL_TODAY"
        else next((b for b in by_fy if b.label == financial_year), _build_block(financial_year))
    )

    return VehiclePnLResponse(
        vehicle_no=v_no,
        monthly_emi=monthly_emi,
        km_rate=km_rate,
        selected_fy=selected,
        till_today=till,
        by_fy=by_fy,
        expense_breakdown=dict(expense_breakdown),
    )


def _format_month_label(ym: str) -> str:
    try:
        return datetime.strptime(f"{ym}-01", "%Y-%m-%d").strftime("%b %Y")
    except ValueError:
        return ym


@router.get("/driver-report", response_model=DriverReportResponse)
async def get_driver_report(
    financial_year: str = Query(default="2026-27"),
    vehicle_no: Optional[str] = None,
    driver_id: Optional[str] = None,
    month: Optional[str] = None,
    search: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> DriverReportResponse:
    """Return Monthly and Trip-Based Driver Reports (advances, KM*, diesel, bhatta, settlement & salary)."""
    vehicles = await db.vehicles.find({}).to_list(length=500)
    drivers = await db.drivers.find({}).to_list(length=500)
    driver_map = {d["_id"]: d for d in drivers}

    veh_info: Dict[str, dict] = {}
    for v in vehicles:
        vno = v["vehicle_no"]
        d_oid = v.get("assigned_driver_id")
        d_doc = driver_map.get(d_oid) if d_oid else None
        veh_info[vno] = {
            "driver_id": str(d_oid) if d_oid else None,
            "driver_name": (d_doc["name"] if d_doc else v.get("assigned_driver_name")) or "Unassigned",
            "driver_phone": (d_doc.get("phone") if d_doc else v.get("assigned_driver_phone")),
            "monthly_salary": float((d_doc or {}).get("monthly_salary") or 0.0),
        }

    allowed_vehicles: Optional[List[str]] = None
    if vehicle_no and vehicle_no.strip():
        clean_v = vehicle_no.strip().upper().replace(" ", "")
        allowed_vehicles = [clean_v]
    if driver_id and driver_id.strip():
        try:
            d_filter_oid = ObjectId(driver_id.strip())
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid driver_id")
        drv_vehicles = [v["vehicle_no"] for v in vehicles if v.get("assigned_driver_id") == d_filter_oid]
        if allowed_vehicles is not None:
            allowed_vehicles = [v for v in allowed_vehicles if v in drv_vehicles]
        else:
            allowed_vehicles = drv_vehicles
        if not allowed_vehicles:
            return DriverReportResponse(
                financial_year=financial_year,
                available_months=[],
                summary=DriverReportSummary(),
                monthly_rows=[],
                trip_rows=[],
            )

    trip_query: dict = {}
    if financial_year and financial_year != "ALL":
        trip_query["financial_year"] = financial_year
    if allowed_vehicles is not None:
        trip_query["vehicle_no"] = {"$in": allowed_vehicles}

    trips = (
        await db.own_vehicle_trips.find(trip_query)
        .sort([("trip_date", -1), ("s_no", -1), ("_id", -1)])
        .to_list(length=5000)
    )

    all_months_set = {str(t["trip_date"])[:7] for t in trips if t.get("trip_date")}
    available_months = sorted(all_months_set, reverse=True)

    month_filter = month.strip() if month and month.strip() and month.strip() != "ALL" else None
    term_low = search.strip().lower() if search and search.strip() else None

    monthly_buckets: Dict[tuple[str, str], dict] = {}

    def _get_bucket(ym: str, vno: str) -> dict:
        key = (ym, vno)
        if key not in monthly_buckets:
            info = veh_info.get(vno, {})
            monthly_buckets[key] = {
                "month": ym,
                "month_label": _format_month_label(ym),
                "vehicle_no": vno,
                "driver_id": info.get("driver_id"),
                "driver_name": info.get("driver_name", "Unassigned"),
                "driver_phone": info.get("driver_phone"),
                "monthly_salary": round(float(info.get("monthly_salary") or 0.0), 2),
                "trip_count": 0,
                "cycle_count": 0,
                "total_km": 0,
                "km_amount": 0.0,
                "dr_advance_total": 0.0,
                "uria_total": 0.0,
                "toll_ext_total": 0.0,
                "diesel_deduction": 0.0,
                "adjustment_amount": 0.0,
                "driver_settlement_amount": 0.0,
                "paid_amount": 0.0,
                "pending_amount": 0.0,
            }
        return monthly_buckets[key]

    trip_rows: List[DriverTripRow] = []
    for t in trips:
        ym = str(t["trip_date"])[:7]
        if month_filter and ym != month_filter:
            continue
        vno = t["vehicle_no"]
        info = veh_info.get(vno, {})
        d_name = info.get("driver_name", "Unassigned")
        if term_low:
            hay = " ".join(
                [
                    str(t.get("s_no", "")),
                    str(t.get("trip_date", "")),
                    vno,
                    d_name,
                    t.get("from_location", ""),
                    t.get("to_location", ""),
                    t.get("transporter_name", ""),
                ]
            ).lower()
            if term_low not in hay:
                continue
        b = _get_bucket(ym, vno)
        b["trip_count"] += 1
        b["dr_advance_total"] = round(b["dr_advance_total"] + float(t.get("dr_advance_total", 0.0)), 2)
        b["uria_total"] = round(b["uria_total"] + float(t.get("uria", 0.0)), 2)
        b["toll_ext_total"] = round(b["toll_ext_total"] + float(t.get("toll_ext", 0.0)), 2)

        tranches = [
            DrAdvanceTranche(
                amount=tr["amount"],
                pay_date=date.fromisoformat(tr["pay_date"][:10]) if tr.get("pay_date") else None,
                notes=tr.get("notes"),
            )
            for tr in t.get("dr_advance_tranches", [])
        ]

        trip_rows.append(
            DriverTripRow(
                trip_id=str(t["_id"]),
                s_no=t["s_no"],
                trip_date=date.fromisoformat(str(t["trip_date"])[:10]),
                month=ym,
                vehicle_no=vno,
                driver_id=info.get("driver_id"),
                driver_name=info.get("driver_name", "Unassigned"),
                from_location=t["from_location"],
                to_location=t["to_location"],
                transporter_name=t["transporter_name"],
                fair=float(t.get("fair", 0.0)),
                dr_advance_total=float(t.get("dr_advance_total", 0.0)),
                dr_advance_tranches=tranches,
                uria=float(t.get("uria", 0.0)),
                toll_ext=float(t.get("toll_ext", 0.0)),
            )
        )

    monthly_rows: List[DriverMonthlyRow] = [
        DriverMonthlyRow(**b) for (_, _), b in monthly_buckets.items()
    ]

    monthly_rows.sort(key=lambda r: r.vehicle_no)
    monthly_rows.sort(key=lambda r: r.month, reverse=True)

    summary = DriverReportSummary(
        trip_count=len(trip_rows),
        months_count=len({m.month for m in monthly_rows}),
        dr_advance_total=round(sum(m.dr_advance_total for m in monthly_rows), 2),
        uria_total=round(sum(m.uria_total for m in monthly_rows), 2),
        toll_ext_total=round(sum(m.toll_ext_total for m in monthly_rows), 2),
        monthly_salary_total=round(sum(m.monthly_salary for m in monthly_rows), 2),
    )

    return DriverReportResponse(
        financial_year=financial_year,
        available_months=available_months,
        summary=summary,
        monthly_rows=monthly_rows,
        trip_rows=trip_rows,
    )
