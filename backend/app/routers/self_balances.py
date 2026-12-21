"""Historical Self Vehicle Balance recovery endpoints."""

from datetime import datetime, timezone
from typing import Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.pump_and_balance import (
    SelfBalanceCreate,
    SelfBalanceListResponse,
    SelfBalanceOut,
    SelfBalanceReceiveRequest,
    SelfBalanceSummary,
    SelfBalanceUpdate,
    serialize_self_balance,
)

router = APIRouter(prefix="/self-balances", tags=["Self Vehicle Balance"])


async def _next_s_no(db: AsyncIOMotorDatabase) -> int:
    last = (
        await db.self_vehicle_balances.find({})
        .sort("s_no", -1)
        .limit(1)
        .to_list(length=1)
    )
    return (last[0]["s_no"] + 1) if last else 1


def _compute_fields(
    fair: float,
    comi_ext: float,
    advance: float,
    balance_rcd: float,
    explicit_settled: Optional[bool],
) -> tuple[float, float, bool]:
    bal = round(float(fair) - float(comi_ext) - float(advance), 2)
    diff = round(bal - float(balance_rcd), 2)
    settled = explicit_settled if explicit_settled is not None else (diff <= 0)
    return bal, diff, settled


@router.get("", response_model=SelfBalanceListResponse)
async def list_self_balances(
    status_filter: Literal["ALL", "OPEN", "SETTLED"] = Query(default="ALL"),
    search: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SelfBalanceListResponse:
    """List Self Vehicle Balance recovery records with full & open-only totals."""
    all_docs = (
        await db.self_vehicle_balances.find({})
        .sort([("trip_date", -1), ("s_no", -1), ("_id", -1)])
        .to_list(length=2000)
    )

    summary = SelfBalanceSummary(total_count=len(all_docs))
    filtered = []
    term = search.strip().lower() if search and search.strip() else None

    for d in all_docs:
        if d.get("is_settled", False):
            summary.settled_count += 1
        else:
            summary.open_count += 1
            summary.open_difference = round(
                summary.open_difference + float(d["difference"]), 2
            )
        summary.total_fair = round(summary.total_fair + float(d["fair"]), 2)
        summary.total_balance = round(summary.total_balance + float(d["balance"]), 2)
        summary.total_received = round(
            summary.total_received + float(d["balance_rcd"]), 2
        )
        summary.total_difference = round(
            summary.total_difference + float(d["difference"]), 2
        )

        if status_filter == "OPEN" and d.get("is_settled", False):
            continue
        if status_filter == "SETTLED" and not d.get("is_settled", False):
            continue
        if term:
            hay = f"{d['vehicle_no']} {d['from_location']} {d['to_location']} {d['transporter_name']}".lower()
            if term not in hay:
                continue
        filtered.append(serialize_self_balance(d))

    return SelfBalanceListResponse(items=filtered, summary=summary)


@router.post("", response_model=SelfBalanceOut, status_code=status.HTTP_201_CREATED)
async def create_self_balance(
    payload: SelfBalanceCreate,
    current_user: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SelfBalanceOut:
    bal, diff, settled = _compute_fields(
        payload.fair,
        payload.comi_ext,
        payload.advance,
        payload.balance_rcd,
        payload.is_settled,
    )
    s_no = payload.s_no or await _next_s_no(db)
    now = datetime.now(timezone.utc)
    doc = {
        "s_no": s_no,
        "trip_date": payload.trip_date.isoformat(),
        "vehicle_no": payload.vehicle_no,
        "from_location": payload.from_location.strip(),
        "to_location": payload.to_location.strip(),
        "transporter_name": payload.transporter_name.strip(),
        "fair": round(payload.fair, 2),
        "comi_ext": round(payload.comi_ext, 2),
        "advance": round(payload.advance, 2),
        "balance": bal,
        "adv_pay_date": payload.adv_pay_date.isoformat()
        if payload.adv_pay_date
        else None,
        "balance_rcd": round(payload.balance_rcd, 2),
        "receipt_date": payload.receipt_date.isoformat()
        if payload.receipt_date
        else None,
        "difference": diff,
        "remarks": payload.remarks.strip() if payload.remarks else None,
        "is_settled": settled,
        "created_by": current_user["_id"],
        "created_at": now,
        "updated_at": now,
    }
    res = await db.self_vehicle_balances.insert_one(doc)
    created = await db.self_vehicle_balances.find_one({"_id": res.inserted_id})
    return serialize_self_balance(created)


@router.patch("/{record_id}", response_model=SelfBalanceOut)
async def update_self_balance(
    record_id: str,
    payload: SelfBalanceUpdate,
    _: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SelfBalanceOut:
    try:
        oid = ObjectId(record_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid id")

    existing = await db.self_vehicle_balances.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")

    fair = payload.fair if payload.fair is not None else existing["fair"]
    comi = payload.comi_ext if payload.comi_ext is not None else existing["comi_ext"]
    adv = payload.advance if payload.advance is not None else existing["advance"]
    rcd = payload.balance_rcd if payload.balance_rcd is not None else existing["balance_rcd"]
    bal, diff, settled = _compute_fields(
        fair, comi, adv, rcd, payload.is_settled
    )

    updates: dict = {
        "fair": round(fair, 2),
        "comi_ext": round(comi, 2),
        "advance": round(adv, 2),
        "balance": bal,
        "balance_rcd": round(rcd, 2),
        "difference": diff,
        "is_settled": settled,
        "updated_at": datetime.now(timezone.utc),
    }
    if payload.trip_date is not None:
        updates["trip_date"] = payload.trip_date.isoformat()
    if payload.vehicle_no is not None:
        updates["vehicle_no"] = " ".join(payload.vehicle_no.strip().split()).upper().replace(" ", "")
    if payload.from_location is not None:
        updates["from_location"] = payload.from_location.strip()
    if payload.to_location is not None:
        updates["to_location"] = payload.to_location.strip()
    if payload.transporter_name is not None:
        updates["transporter_name"] = payload.transporter_name.strip()
    if payload.adv_pay_date is not None:
        updates["adv_pay_date"] = payload.adv_pay_date.isoformat()
    if payload.receipt_date is not None:
        updates["receipt_date"] = payload.receipt_date.isoformat()
    if payload.remarks is not None:
        updates["remarks"] = payload.remarks.strip() or None

    updated = await db.self_vehicle_balances.find_one_and_update(
        {"_id": oid}, {"$set": updates}, return_document=True
    )
    return serialize_self_balance(updated)


@router.post("/{record_id}/receive", response_model=SelfBalanceOut)
async def receive_self_balance(
    record_id: str,
    payload: SelfBalanceReceiveRequest,
    _: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SelfBalanceOut:
    """Record recovery payment against a historical Self Vehicle Balance row."""
    try:
        oid = ObjectId(record_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid id")

    existing = await db.self_vehicle_balances.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")

    new_rcd = round(float(existing["balance_rcd"]) + float(payload.amount_received), 2)
    bal, diff, settled = _compute_fields(
        existing["fair"],
        existing["comi_ext"],
        existing["advance"],
        new_rcd,
        payload.mark_settled,
    )
    updates = {
        "balance": bal,
        "balance_rcd": new_rcd,
        "receipt_date": payload.receipt_date.isoformat(),
        "difference": diff,
        "is_settled": settled,
        "remarks": payload.remarks.strip()
        if payload.remarks
        else ("Nil" if settled and diff <= 0 else existing.get("remarks")),
        "updated_at": datetime.now(timezone.utc),
    }
    updated = await db.self_vehicle_balances.find_one_and_update(
        {"_id": oid}, {"$set": updates}, return_document=True
    )
    return serialize_self_balance(updated)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_self_balance(
    record_id: str,
    _: dict = Depends(require_roles("admin", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    try:
        oid = ObjectId(record_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid id")
    res = await db.self_vehicle_balances.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
