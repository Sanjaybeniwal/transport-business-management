"""Brokerage trips endpoints (unified #OP Operator Payable & $SP Party Billing)."""

from datetime import date, datetime, timezone
from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.brokerage import (
    AddAdvanceRequest,
    BrokerageListResponse,
    BrokerageSummaryTotals,
    BrokerageTripCreate,
    BrokerageTripOut,
    BrokerageTripUpdate,
    PodStatus,
    PodUpdateRequest,
    SideAggregateTotals,
    compute_ledger_side,
    compute_margin,
    serialize_brokerage_trip,
)

router = APIRouter(prefix="/brokerage-trips", tags=["Brokerage Trips"])


async def _resolve_party_name(
    db: AsyncIOMotorDatabase, party_id: Optional[str], party_name: Optional[str], label: str
) -> tuple[Optional[ObjectId], str]:
    if party_id:
        try:
            oid = ObjectId(party_id)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid {label}_id",
            )
        doc = await db.parties.find_one({"_id": oid})
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{label.title()} not found",
            )
        return oid, doc["name"]
    if party_name and party_name.strip():
        cleaned = " ".join(party_name.strip().split())
        existing = await db.parties.find_one({"name": cleaned})
        if existing:
            return existing["_id"], existing["name"]
        now = datetime.now(timezone.utc)
        p_type = "TRANSPORTER" if label == "transporter" else "OPERATOR"
        res = await db.parties.insert_one(
            {
                "name": cleaned,
                "party_type": p_type,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )
        return res.inserted_id, cleaned
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Either {label}_id or {label}_name is required",
    )


async def _next_s_no(db: AsyncIOMotorDatabase, financial_year: str) -> int:
    last = (
        await db.brokerage_trips.find({"financial_year": financial_year})
        .sort("s_no", -1)
        .limit(1)
        .to_list(length=1)
    )
    return (last[0]["s_no"] + 1) if last else 1


def _accumulate_side(agg: SideAggregateTotals, side: dict) -> None:
    agg.fair = round(agg.fair + side["fair"], 2)
    agg.mamul = round(agg.mamul + side["mamul"], 2)
    agg.advance = round(agg.advance + side["advance_total"], 2)
    agg.balance = round(agg.balance + side["balance"], 2)
    agg.hammali_tds = round(agg.hammali_tds + side["hammali_tds"], 2)
    agg.net_amount = round(agg.net_amount + side["net_amount"], 2)
    agg.bal_pay = round(agg.bal_pay + side.get("bal_pay", 0.0), 2)
    agg.gap = round(agg.gap + side["gap"], 2)
    if side.get("pod_status") == "Submitted":
        agg.pod_submitted_count += 1
    else:
        agg.pod_pending_count += 1


@router.get("", response_model=BrokerageListResponse)
async def list_brokerage_trips(
    financial_year: Optional[str] = Query(default="2026-27"),
    search: Optional[str] = None,
    transporter_id: Optional[str] = None,
    operator_id: Optional[str] = None,
    party_pod_status: Optional[PodStatus] = None,
    operator_pod_status: Optional[PodStatus] = None,
    party_pending_only: bool = False,
    operator_pending_only: bool = False,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageListResponse:
    """List brokerage trips with full server-computed totals across all matching rows."""
    query: dict = {}
    if financial_year and financial_year != "ALL":
        query["financial_year"] = financial_year
    if transporter_id:
        query["transporter_id"] = ObjectId(transporter_id)
    if operator_id:
        query["operator_id"] = ObjectId(operator_id)
    if party_pod_status:
        query["party_billing.pod_status"] = party_pod_status
    if operator_pod_status:
        query["operator_payable.pod_status"] = operator_pod_status
    if party_pending_only:
        query["party_billing.gap"] = {"$gt": 0}
    if operator_pending_only:
        query["operator_payable.gap"] = {"$gt": 0}
    if date_from or date_to:
        date_q: dict = {}
        if date_from:
            date_q["$gte"] = date_from.isoformat()
        if date_to:
            date_q["$lte"] = date_to.isoformat()
        query["trip_date"] = date_q
    if search and search.strip():
        term = search.strip()
        or_clauses = [
            {"vehicle_no": {"$regex": term, "$options": "i"}},
            {"from_location": {"$regex": term, "$options": "i"}},
            {"to_location": {"$regex": term, "$options": "i"}},
            {"transporter_name": {"$regex": term, "$options": "i"}},
            {"operator_name": {"$regex": term, "$options": "i"}},
        ]
        if term.isdigit():
            or_clauses.append({"s_no": int(term)})
        query["$or"] = or_clauses

    docs = (
        await db.brokerage_trips.find(query)
        .sort([("financial_year", -1), ("trip_date", -1), ("s_no", -1), ("_id", -1)])
        .to_list(length=2000)
    )

    summary = BrokerageSummaryTotals(trip_count=len(docs))
    items = []
    for doc in docs:
        _accumulate_side(summary.party, doc["party_billing"])
        _accumulate_side(summary.operator, doc["operator_payable"])
        summary.freight_diff = round(
            summary.freight_diff + doc["margin"]["freight_diff"], 2
        )
        summary.mamul_diff = round(
            summary.mamul_diff + doc["margin"]["mamul_diff"], 2
        )
        summary.gross_margin = round(
            summary.gross_margin + doc["margin"]["gross_margin"], 2
        )
        items.append(serialize_brokerage_trip(doc))

    return BrokerageListResponse(items=items, summary=summary)


@router.post("", response_model=BrokerageTripOut, status_code=status.HTTP_201_CREATED)
async def create_brokerage_trip(
    payload: BrokerageTripCreate,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageTripOut:
    """Create a unified brokerage trip (#OP + $SP)."""
    trans_id, trans_name = await _resolve_party_name(
        db, payload.transporter_id, payload.transporter_name, "transporter"
    )
    op_id, op_name = await _resolve_party_name(
        db, payload.operator_id, payload.operator_name, "operator"
    )
    s_no = payload.s_no or await _next_s_no(db, payload.financial_year)

    party_doc = compute_ledger_side(payload.party_billing)
    operator_doc = compute_ledger_side(payload.operator_payable)
    margin_doc = compute_margin(party_doc, operator_doc)

    now = datetime.now(timezone.utc)
    doc = {
        "s_no": s_no,
        "financial_year": payload.financial_year,
        "trip_date": payload.trip_date.isoformat(),
        "vehicle_no": payload.vehicle_no,
        "from_location": payload.from_location,
        "to_location": payload.to_location,
        "transporter_id": trans_id,
        "transporter_name": trans_name,
        "operator_id": op_id,
        "operator_name": op_name,
        "party_billing": party_doc,
        "operator_payable": operator_doc,
        "margin": margin_doc,
        "created_by": current_user["_id"],
        "updated_by": current_user["_id"],
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.brokerage_trips.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Trip S.No {s_no} already exists in FY {payload.financial_year}",
        )
    await db.vehicles.update_one(
        {"vehicle_no": payload.vehicle_no},
        {
            "$setOnInsert": {
                "ownership_type": "MARKET",
                "default_operator_id": op_id,
                "default_operator_name": op_name,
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
    created = await db.brokerage_trips.find_one({"_id": res.inserted_id})
    return serialize_brokerage_trip(created)


@router.get("/{trip_id}", response_model=BrokerageTripOut)
async def get_brokerage_trip(
    trip_id: str,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageTripOut:
    """Get a single brokerage trip."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")
    doc = await db.brokerage_trips.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return serialize_brokerage_trip(doc)


@router.patch("/{trip_id}", response_model=BrokerageTripOut)
async def update_brokerage_trip(
    trip_id: str,
    payload: BrokerageTripUpdate,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageTripOut:
    """Update a brokerage trip and recalculate balances and margins."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    existing = await db.brokerage_trips.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    updates: dict = {}
    if payload.trip_date is not None:
        updates["trip_date"] = payload.trip_date.isoformat()
    if payload.vehicle_no is not None:
        updates["vehicle_no"] = payload.vehicle_no
    if payload.from_location is not None:
        updates["from_location"] = " ".join(payload.from_location.strip().split())
    if payload.to_location is not None:
        updates["to_location"] = " ".join(payload.to_location.strip().split())
    if payload.transporter_id is not None or payload.transporter_name is not None:
        t_id, t_name = await _resolve_party_name(
            db, payload.transporter_id, payload.transporter_name, "transporter"
        )
        updates["transporter_id"] = t_id
        updates["transporter_name"] = t_name
    if payload.operator_id is not None or payload.operator_name is not None:
        o_id, o_name = await _resolve_party_name(
            db, payload.operator_id, payload.operator_name, "operator"
        )
        updates["operator_id"] = o_id
        updates["operator_name"] = o_name

    party_doc = existing["party_billing"]
    operator_doc = existing["operator_payable"]
    if payload.party_billing is not None:
        party_doc = compute_ledger_side(
            payload.party_billing,
            batch_id=existing["party_billing"].get("settlement_batch_id"),
        )
        updates["party_billing"] = party_doc
    if payload.operator_payable is not None:
        operator_doc = compute_ledger_side(
            payload.operator_payable,
            batch_id=existing["operator_payable"].get("settlement_batch_id"),
        )
        updates["operator_payable"] = operator_doc

    updates["margin"] = compute_margin(party_doc, operator_doc)
    updates["updated_by"] = current_user["_id"]
    updates["updated_at"] = datetime.now(timezone.utc)

    updated = await db.brokerage_trips.find_one_and_update(
        {"_id": oid},
        {"$set": updates},
        return_document=True,
    )
    return serialize_brokerage_trip(updated)


@router.post("/{trip_id}/advances", response_model=BrokerageTripOut)
async def add_advance_tranche(
    trip_id: str,
    payload: AddAdvanceRequest,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageTripOut:
    """Append an advance tranche to PARTY ($SP) or OPERATOR (#OP) side."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    existing = await db.brokerage_trips.find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    side_key = "party_billing" if payload.side == "PARTY" else "operator_payable"
    side_doc = dict(existing[side_key])
    tranches = list(side_doc.get("advance_tranches", []))
    pay_date_str = payload.pay_date.isoformat() if payload.pay_date else None
    tranches.append(
        {
            "amount": round(float(payload.amount), 2),
            "pay_date": pay_date_str,
            "mode": payload.mode,
            "pump_tx_id": payload.pump_tx_id,
            "reference": payload.reference,
            "notes": payload.notes,
        }
    )

    adv_total = round(sum(t["amount"] for t in tranches), 2)
    latest_date = side_doc.get("adv_pay_date")
    if pay_date_str and (not latest_date or pay_date_str > latest_date):
        latest_date = pay_date_str

    balance = round(side_doc["fair"] - side_doc["mamul"] - adv_total, 2)
    net_amount = round(balance + side_doc["hammali_tds"], 2)
    gap = round(net_amount - side_doc.get("bal_pay", 0.0), 2)

    side_doc["advance_tranches"] = tranches
    side_doc["advance_total"] = adv_total
    side_doc["adv_pay_date"] = latest_date
    side_doc["balance"] = balance
    side_doc["net_amount"] = net_amount
    side_doc["gap"] = gap

    updated = await db.brokerage_trips.find_one_and_update(
        {"_id": oid},
        {
            "$set": {
                side_key: side_doc,
                "updated_by": current_user["_id"],
                "updated_at": datetime.now(timezone.utc),
            }
        },
        return_document=True,
    )
    return serialize_brokerage_trip(updated)


@router.patch("/{trip_id}/pod", response_model=BrokerageTripOut)
async def update_pod_status(
    trip_id: str,
    payload: PodUpdateRequest,
    current_user: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> BrokerageTripOut:
    """Update POD status and date on PARTY or OPERATOR side."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")

    side_key = "party_billing" if payload.side == "PARTY" else "operator_payable"
    pod_date = payload.pod_date.isoformat() if payload.pod_date else None
    updated = await db.brokerage_trips.find_one_and_update(
        {"_id": oid},
        {
            "$set": {
                f"{side_key}.pod_status": payload.pod_status,
                f"{side_key}.pod_date": pod_date,
                "updated_by": current_user["_id"],
                "updated_at": datetime.now(timezone.utc),
            }
        },
        return_document=True,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return serialize_brokerage_trip(updated)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_brokerage_trip(
    trip_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a brokerage trip."""
    try:
        oid = ObjectId(trip_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid trip id")
    res = await db.brokerage_trips.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
