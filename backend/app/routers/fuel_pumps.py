"""Fuel Pump ledger endpoints (credit payments, diesel fills, QR codes, #OP advance links)."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from uuid import uuid4
from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.pump_and_balance import (
    FuelLedgerResponse,
    FuelLedgerSummary,
    FuelPumpCreate,
    FuelPumpOut,
    FuelPumpUpdate,
    FuelTxCreate,
    FuelTxOut,
    FuelTxType,
    serialize_fuel_tx,
    serialize_pump,
)

router = APIRouter(prefix="/fuel-pumps", tags=["Fuel Pumps & Diesel"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "pump_qr"


async def _recompute_pump_balances(
    db: AsyncIOMotorDatabase, pump_oid: ObjectId, opening_balance: float
) -> None:
    """Recompute chronological running balances for a pump."""
    txs = (
        await db.fuel_transactions.find({"pump_id": pump_oid})
        .sort([("tx_date", 1), ("created_at", 1), ("_id", 1)])
        .to_list(length=5000)
    )
    bal = round(float(opening_balance), 2)
    for tx in txs:
        bal = round(
            bal + float(tx.get("credit_amount", 0.0)) - float(tx.get("diesel_amount", 0.0)),
            2,
        )
        if tx.get("running_balance") != bal:
            await db.fuel_transactions.update_one(
                {"_id": tx["_id"]}, {"$set": {"running_balance": bal}}
            )


async def _recalc_brokerage_operator_side(
    db: AsyncIOMotorDatabase, trip_oid: ObjectId, user_id: ObjectId
) -> None:
    trip = await db.brokerage_trips.find_one({"_id": trip_oid})
    if not trip:
        return
    op = dict(trip["operator_payable"])
    tranches = op.get("advance_tranches", [])
    adv_total = round(sum(float(t["amount"]) for t in tranches), 2)
    dates = [t["pay_date"] for t in tranches if t.get("pay_date")]
    latest_date = max(dates) if dates else op.get("adv_pay_date")
    balance = round(float(op["fair"]) - float(op["mamul"]) - adv_total, 2)
    net_amount = round(balance + float(op.get("hammali_tds", 0.0)), 2)
    gap = round(net_amount - float(op.get("bal_pay", 0.0)), 2)

    op["advance_total"] = adv_total
    op["adv_pay_date"] = latest_date
    op["balance"] = balance
    op["net_amount"] = net_amount
    op["gap"] = gap

    await db.brokerage_trips.update_one(
        {"_id": trip_oid},
        {
            "$set": {
                "operator_payable": op,
                "updated_by": user_id,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )


@router.get("", response_model=List[FuelPumpOut])
async def list_pumps(
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[FuelPumpOut]:
    docs = await db.fuel_pumps.find({}).sort("name", 1).to_list(length=100)
    return [serialize_pump(d) for d in docs]


@router.post("", response_model=FuelPumpOut, status_code=status.HTTP_201_CREATED)
async def create_pump(
    payload: FuelPumpCreate,
    _: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FuelPumpOut:
    now = datetime.now(timezone.utc)
    doc = {
        "name": " ".join(payload.name.strip().split()),
        "opening_balance": round(float(payload.opening_balance), 2),
        "qr_image_urls": [],
        "notes": payload.notes.strip() if payload.notes else None,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.fuel_pumps.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Fuel pump '{doc['name']}' already exists",
        )
    created = await db.fuel_pumps.find_one({"_id": res.inserted_id})
    return serialize_pump(created)


@router.patch("/{pump_id}", response_model=FuelPumpOut)
async def update_pump(
    pump_id: str,
    payload: FuelPumpUpdate,
    _: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FuelPumpOut:
    try:
        oid = ObjectId(pump_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid pump id")

    existing = await db.fuel_pumps.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pump not found")

    updates: dict = {}
    if payload.name is not None:
        updates["name"] = " ".join(payload.name.strip().split())
    if payload.opening_balance is not None:
        updates["opening_balance"] = round(float(payload.opening_balance), 2)
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip() or None
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    updates["updated_at"] = datetime.now(timezone.utc)

    updated = await db.fuel_pumps.find_one_and_update(
        {"_id": oid}, {"$set": updates}, return_document=True
    )
    if payload.opening_balance is not None:
        await _recompute_pump_balances(db, oid, updated["opening_balance"])
    return serialize_pump(updated)


@router.post("/{pump_id}/qr", response_model=FuelPumpOut)
async def upload_pump_qr(
    pump_id: str,
    file: UploadFile = File(...),
    _: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FuelPumpOut:
    """Upload a payment QR image (PNG/JPEG/WEBP) for a fuel pump."""
    try:
        oid = ObjectId(pump_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid pump id")
    pump = await db.fuel_pumps.find_one({"_id": oid})
    if not pump:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pump not found")

    ext = Path(file.filename or "qr.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPG, or WEBP QR images are allowed",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    fname = f"{pump_id}_{uuid4().hex[:8]}{ext}"
    dest = UPLOAD_DIR / fname
    content = await file.read()
    dest.write_bytes(content)

    url = f"/api/v1/fuel-pumps/qr-files/{fname}"
    updated = await db.fuel_pumps.find_one_and_update(
        {"_id": oid},
        {"$push": {"qr_image_urls": url}, "$set": {"updated_at": datetime.now(timezone.utc)}},
        return_document=True,
    )
    return serialize_pump(updated)


@router.get("/qr-files/{filename}")
async def get_qr_file(filename: str):
    """Serve uploaded pump QR image safely."""
    safe_name = Path(filename).name
    target = UPLOAD_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR image not found")
    return FileResponse(target)


@router.get("/{pump_id}/transactions", response_model=FuelLedgerResponse)
async def list_pump_transactions(
    pump_id: str,
    search: Optional[str] = None,
    tx_type: Optional[FuelTxType] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FuelLedgerResponse:
    try:
        oid = ObjectId(pump_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid pump id")
    pump = await db.fuel_pumps.find_one({"_id": oid})
    if not pump:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pump not found")

    query: dict = {"pump_id": oid}
    if tx_type:
        query["tx_type"] = tx_type
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"description": {"$regex": term, "$options": "i"}},
            {"vehicle_no": {"$regex": term, "$options": "i"}},
            {"tx_date": {"$regex": term, "$options": "i"}},
            {"tx_type": {"$regex": term, "$options": "i"}},
        ]

    docs = (
        await db.fuel_transactions.find(query)
        .sort([("tx_date", -1), ("created_at", -1), ("_id", -1)])
        .to_list(length=5000)
    )
    total_liters = round(sum(float(d.get("quantity_liters", 0.0)) for d in docs), 2)
    total_credit = round(sum(float(d.get("credit_amount", 0.0)) for d in docs), 2)
    total_diesel = round(sum(float(d.get("diesel_amount", 0.0)) for d in docs), 2)
    opening = float(pump.get("opening_balance", 0.0))
    if tx_type or (search and search.strip()):
        all_docs = await db.fuel_transactions.find({"pump_id": oid}).to_list(length=5000)
        full_cred = sum(float(d.get("credit_amount", 0.0)) for d in all_docs)
        full_die = sum(float(d.get("diesel_amount", 0.0)) for d in all_docs)
        closing = round(opening + full_cred - full_die, 2)
    else:
        closing = round(opening + total_credit - total_diesel, 2)

    return FuelLedgerResponse(
        pump=serialize_pump(pump),
        items=[serialize_fuel_tx(d) for d in docs],
        summary=FuelLedgerSummary(
            opening_balance=opening,
            total_liters=total_liters,
            total_credit=total_credit,
            total_diesel=total_diesel,
            closing_balance=closing,
        ),
    )


@router.post("/{pump_id}/transactions", response_model=FuelTxOut, status_code=status.HTTP_201_CREATED)
async def create_pump_transaction(
    pump_id: str,
    payload: FuelTxCreate,
    current_user: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> FuelTxOut:
    """Create a Cred Pay or Diesel Fill transaction (optionally linked to #OP trip advance)."""
    try:
        pump_oid = ObjectId(pump_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid pump id")
    pump = await db.fuel_pumps.find_one({"_id": pump_oid})
    if not pump:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pump not found")

    if payload.tx_type == "CREDIT_PAYMENT":
        credit_amt = round(float(payload.credit_amount), 2)
        diesel_amt = 0.0
        qty = 0.0
        desc = payload.description or "Cred Pay"
    else:
        credit_amt = 0.0
        diesel_amt = round(float(payload.diesel_amount), 2)
        qty = round(float(payload.quantity_liters), 2)
        desc = payload.vehicle_no or payload.description or "Diesel Fill"

    brokerage_oid = None
    if payload.linked_brokerage_trip_id:
        try:
            brokerage_oid = ObjectId(payload.linked_brokerage_trip_id)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid linked_brokerage_trip_id",
            )
        trip = await db.brokerage_trips.find_one({"_id": brokerage_oid})
        if not trip:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked brokerage trip not found",
            )

    tx_id = ObjectId()
    now = datetime.now(timezone.utc)
    doc = {
        "_id": tx_id,
        "pump_id": pump_oid,
        "tx_date": payload.tx_date.isoformat(),
        "tx_type": payload.tx_type,
        "description": desc,
        "vehicle_no": payload.vehicle_no,
        "quantity_liters": qty,
        "credit_amount": credit_amt,
        "diesel_amount": diesel_amt,
        "running_balance": 0.0,
        "linked_brokerage_trip_id": brokerage_oid,
        "linked_own_trip_id": ObjectId(payload.linked_own_trip_id)
        if payload.linked_own_trip_id
        else None,
        "created_by": current_user["_id"],
        "created_at": now,
    }
    await db.fuel_transactions.insert_one(doc)
    await _recompute_pump_balances(db, pump_oid, float(pump.get("opening_balance", 0.0)))

    # Link Diesel Fill as #OP Advance tranche on Brokerage Trip
    if brokerage_oid and payload.tx_type == "DIESEL_FILL" and diesel_amt > 0:
        tranche = {
            "amount": diesel_amt,
            "pay_date": payload.tx_date.isoformat(),
            "mode": "DIESEL_PUMP",
            "pump_tx_id": str(tx_id),
            "reference": pump["name"],
            "notes": f"Diesel {qty}L @ {pump['name']}",
        }
        await db.brokerage_trips.update_one(
            {"_id": brokerage_oid},
            {"$push": {"operator_payable.advance_tranches": tranche}},
        )
        await _recalc_brokerage_operator_side(db, brokerage_oid, current_user["_id"])

    created = await db.fuel_transactions.find_one({"_id": tx_id})
    return serialize_fuel_tx(created)


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pump_transaction(
    tx_id: str,
    current_user: dict = Depends(require_roles("admin", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a pump transaction, recalculate balances, and unlink any #OP advance tranche."""
    try:
        oid = ObjectId(tx_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid tx id")

    existing = await db.fuel_transactions.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    await db.fuel_transactions.delete_one({"_id": oid})
    pump = await db.fuel_pumps.find_one({"_id": existing["pump_id"]})
    if pump:
        await _recompute_pump_balances(
            db, existing["pump_id"], float(pump.get("opening_balance", 0.0))
        )

    if existing.get("linked_brokerage_trip_id"):
        trip_oid = existing["linked_brokerage_trip_id"]
        await db.brokerage_trips.update_one(
            {"_id": trip_oid},
            {"$pull": {"operator_payable.advance_tranches": {"pump_tx_id": tx_id}}},
        )
        await _recalc_brokerage_operator_side(db, trip_oid, current_user["_id"])
