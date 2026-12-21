"""Batch settlement endpoints for Brokerage (#OP Operator & $SP Party) trips."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.brokerage import (
    SettlementBatchCreate,
    SettlementBatchOut,
    SettlementSide,
    serialize_settlement_batch,
)

router = APIRouter(prefix="/settlement-batches", tags=["Settlement Batches"])


@router.get("", response_model=List[SettlementBatchOut])
async def list_settlement_batches(
    side: Optional[SettlementSide] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[SettlementBatchOut]:
    """List batch settlement history."""
    query: dict = {}
    if side:
        query["side"] = side
    docs = (
        await db.settlement_batches.find(query)
        .sort("settlement_date", -1)
        .to_list(length=500)
    )
    return [serialize_settlement_batch(doc) for doc in docs]


@router.post("", response_model=SettlementBatchOut, status_code=status.HTTP_201_CREATED)
async def create_settlement_batch(
    payload: SettlementBatchCreate,
    current_user: dict = Depends(require_roles("admin", "accounts", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SettlementBatchOut:
    """Settle 1..N brokerage trips on PARTY_RECEIVABLE ($SP) or OPERATOR_PAYABLE (#OP)."""
    try:
        oids = [ObjectId(tid) for tid in payload.trip_ids]
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    trips = (
        await db.brokerage_trips.find({"_id": {"$in": oids}})
        .sort("s_no", 1)
        .to_list(length=len(oids))
    )
    if len(trips) != len(oids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more selected trips were not found",
        )

    side_key = (
        "party_billing"
        if payload.side == "PARTY_RECEIVABLE"
        else "operator_payable"
    )

    explicit_map: Dict[str, float] = {}
    if payload.allocations:
        for item in payload.allocations:
            if item.allocated_amount is not None:
                explicit_map[item.trip_id] = round(float(item.allocated_amount), 2)

    remaining_pool = round(float(payload.total_paid_received), 2)
    total_expected = 0.0
    allocations_out = []

    for idx, trip in enumerate(trips):
        tid = str(trip["_id"])
        sdoc = trip[side_key]
        expected_due = round(float(sdoc["gap"]), 2)
        total_expected = round(total_expected + expected_due, 2)

        if tid in explicit_map:
            alloc = explicit_map[tid]
        elif idx == len(trips) - 1:
            # Apply whatever remains in the lump-sum pool to the last trip
            alloc = round(remaining_pool, 2)
        else:
            alloc = round(min(max(expected_due, 0.0), max(remaining_pool, 0.0)), 2)
            remaining_pool = round(remaining_pool - alloc, 2)

        new_bal_pay = round(float(sdoc.get("bal_pay", 0.0)) + alloc, 2)
        new_gap = round(float(sdoc["net_amount"]) - new_bal_pay, 2)
        allocations_out.append(
            {
                "trip": trip,
                "expected_due": expected_due,
                "allocated": alloc,
                "new_bal_pay": new_bal_pay,
                "new_gap": new_gap,
            }
        )

    batch_id = ObjectId()
    now = datetime.now(timezone.utc)
    party_oid = ObjectId(payload.party_id) if payload.party_id else None
    inferred_party_name = payload.party_name or (
        trips[0]["transporter_name"]
        if payload.side == "PARTY_RECEIVABLE"
        else trips[0]["operator_name"]
    )

    batch_doc = {
        "_id": batch_id,
        "side": payload.side,
        "party_id": party_oid,
        "party_name": inferred_party_name,
        "settlement_date": payload.settlement_date.isoformat(),
        "total_expected": total_expected,
        "total_paid_received": round(float(payload.total_paid_received), 2),
        "gap": round(total_expected - float(payload.total_paid_received), 2),
        "trip_allocations": [
            {
                "trip_id": a["trip"]["_id"],
                "s_no": a["trip"]["s_no"],
                "vehicle_no": a["trip"]["vehicle_no"],
                "expected_amount": a["expected_due"],
                "allocated_amount": a["allocated"],
                "remaining_gap": a["new_gap"],
            }
            for a in allocations_out
        ],
        "notes": payload.notes,
        "created_by": current_user["_id"],
        "created_at": now,
    }
    await db.settlement_batches.insert_one(batch_doc)

    for a in allocations_out:
        trip_oid = a["trip"]["_id"]
        set_fields = {
            f"{side_key}.bal_pay": a["new_bal_pay"],
            f"{side_key}.bal_pay_date": payload.settlement_date.isoformat(),
            f"{side_key}.settlement_batch_id": str(batch_id),
            f"{side_key}.gap": a["new_gap"],
            "updated_by": current_user["_id"],
            "updated_at": now,
        }
        if payload.remarks is not None and a["new_gap"] <= 0:
            set_fields[f"{side_key}.remarks"] = payload.remarks
        if payload.notes:
            set_fields[f"{side_key}.difference_note"] = payload.notes
        await db.brokerage_trips.update_one({"_id": trip_oid}, {"$set": set_fields})

    created = await db.settlement_batches.find_one({"_id": batch_id})
    return serialize_settlement_batch(created)
