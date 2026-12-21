"""Credit Card Manager endpoints: cards, monthly bill/use snapshots, tx log, & 2-day alerts."""

from datetime import date, datetime, timezone
from typing import List, Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.credit_cards import (
    CreditCardAlertItem,
    CreditCardBoardResponse,
    CreditCardCreate,
    CreditCardOut,
    CreditCardSummary,
    CreditCardTxCreate,
    CreditCardTxOut,
    CreditCardUpdate,
    MonthSnapshotUpdate,
    build_credit_card_out,
    format_cycle_code,
    format_month_label,
    previous_occurrence,
)

router = APIRouter(prefix="/credit-cards", tags=["Credit Card Manager"])

# Initial cards & Nov-26 snapshot imported directly from user's uploaded spreadsheet screenshot.
SCREENSHOT_SEED_CARDS = [
    {"card_label": "HDFC4853", "bank_name": "HDFC", "last4": "4853", "holder_name": "Sanjay", "bill_day": 12, "pay_day": 2, "is_flagged": True, "display_order": 1, "bill_amount": 2226.0, "is_paid": True, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "HDFC3955", "bank_name": "HDFC", "last4": "3955", "holder_name": "Sanjay", "bill_day": 12, "pay_day": 1, "is_flagged": False, "display_order": 2, "bill_amount": 50590.0, "is_paid": True, "use_value": 50.0, "cycle_tag": "01&21"},
    {"card_label": "Indu2829", "bank_name": "IndusInd", "last4": "2829", "holder_name": "Sanjay", "bill_day": 15, "pay_day": 4, "is_flagged": False, "display_order": 3, "bill_amount": 41941.0, "is_paid": True, "use_value": 30.0, "cycle_tag": "15 & 03"},
    {"card_label": "SBI5309", "bank_name": "SBI", "last4": "5309", "holder_name": "Sanjay", "bill_day": 18, "pay_day": 8, "is_flagged": True, "display_order": 4, "bill_amount": 104735.0, "is_paid": True, "use_value": 0.0, "cycle_tag": "02 &22"},
    {"card_label": "SBI6579", "bank_name": "SBI", "last4": "6579", "holder_name": "Sanjay", "bill_day": 18, "pay_day": 8, "is_flagged": True, "display_order": 5, "bill_amount": 20832.0, "is_paid": True, "use_value": 50.0, "cycle_tag": None},
    {"card_label": "IDFC7312", "bank_name": "IDFC", "last4": "7312", "holder_name": "Sanjay", "bill_day": 24, "pay_day": 8, "is_flagged": False, "display_order": 6, "bill_amount": 37615.0, "is_paid": True, "use_value": 15.0, "default_swap_limit": 50.0, "cycle_tag": "Swap=50"},
    {"card_label": "Axis5749", "bank_name": "Axis", "last4": "5749", "holder_name": "Sanjay", "bill_day": 18, "pay_day": 9, "is_flagged": False, "display_order": 7, "bill_amount": 57340.0, "is_paid": True, "use_value": 20.0, "cycle_tag": "19 &07"},
    {"card_label": "RBL7237.", "bank_name": "RBL", "last4": "7237", "holder_name": "Sanjay", "bill_day": 22, "pay_day": 11, "is_flagged": True, "display_order": 8, "bill_amount": 1769.0, "is_paid": False, "use_value": 50.0, "cycle_tag": "180401416/17"},
    {"card_label": "RBL6965", "bank_name": "RBL", "last4": "6965", "holder_name": "Sanjay", "bill_day": 22, "pay_day": 11, "is_flagged": True, "display_order": 9, "bill_amount": 69022.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "ICICI9007", "bank_name": "ICICI", "last4": "9007", "holder_name": "Sanjay", "bill_day": 28, "pay_day": 15, "is_flagged": True, "display_order": 10, "bill_amount": 0.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "ICICI2002", "bank_name": "ICICI", "last4": "2002", "holder_name": "Sanjay", "bill_day": 5, "pay_day": 20, "is_flagged": False, "display_order": 11, "bill_amount": 30708.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "Yes 5642", "bank_name": "Yes Bank", "last4": "5642", "holder_name": "Sanjay", "bill_day": 5, "pay_day": 25, "is_flagged": True, "display_order": 12, "bill_amount": 0.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "Yes 7851", "bank_name": "Yes Bank", "last4": "7851", "holder_name": "Sanjay", "bill_day": 5, "pay_day": 25, "is_flagged": True, "display_order": 13, "bill_amount": 0.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "ICICI0001", "bank_name": "ICICI", "last4": "0001", "holder_name": "Sanjay", "bill_day": 12, "pay_day": 30, "is_flagged": True, "display_order": 14, "bill_amount": 0.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
    {"card_label": "Axis0153", "bank_name": "Axis", "last4": "0153", "holder_name": "Sanjay", "bill_day": 12, "pay_day": 30, "is_flagged": True, "display_order": 15, "bill_amount": 0.0, "is_paid": False, "use_value": 0.0, "cycle_tag": None},
]


async def ensure_screenshot_cards_seeded(db: AsyncIOMotorDatabase) -> None:
    """Seed the 15 screenshot cards & Nov-26 snapshot once when collection is fresh."""
    marker = await db.site_settings.find_one({"key": "credit_cards_seeded"})
    if marker:
        return
    if await db.credit_cards.count_documents({}) > 0:
        await db.site_settings.update_one(
            {"key": "credit_cards_seeded"},
            {"$set": {"key": "credit_cards_seeded", "value": True}},
            upsert=True,
        )
        return

    now = datetime.now(timezone.utc)
    for row in SCREENSHOT_SEED_CARDS:
        card_doc = {
            "card_label": row["card_label"],
            "bank_name": row["bank_name"],
            "last4": row["last4"],
            "holder_name": row["holder_name"],
            "cycle_tag": row.get("cycle_tag"),
            "bill_day": row["bill_day"],
            "pay_day": row["pay_day"],
            "credit_limit": 0.0,
            "default_swap_limit": float(row.get("default_swap_limit") or 0.0),
            "is_flagged": row["is_flagged"],
            "is_active": True,
            "display_order": row["display_order"],
            "notes": None,
            "created_at": now,
            "updated_at": now,
        }
        res = await db.credit_cards.insert_one(card_doc)
        bill_amt = float(row["bill_amount"])
        is_paid = bool(row["is_paid"])
        await db.credit_card_months.insert_one(
            {
                "card_id": res.inserted_id,
                "billing_month": "2026-11",
                "bill_amount": bill_amt,
                "paid_amount": bill_amt if is_paid else 0.0,
                "use_value": float(row["use_value"]),
                "is_paid": is_paid,
                "paid_date": "2026-12-05" if is_paid and bill_amt > 0 else None,
                "remarks": "Imported from sheet (Nov-26)",
                "updated_at": now,
            }
        )
    await db.site_settings.update_one(
        {"key": "credit_cards_seeded"},
        {"$set": {"key": "credit_cards_seeded", "value": True, "updated_at": now}},
        upsert=True,
    )


def _serialize_tx(doc: dict) -> CreditCardTxOut:
    return CreditCardTxOut(
        id=str(doc["_id"]),
        card_id=str(doc["card_id"]),
        card_label=doc.get("card_label", ""),
        billing_month=doc["billing_month"],
        tx_date=str(doc["tx_date"])[:10],
        tx_type=doc["tx_type"],
        amount=round(float(doc.get("amount") or 0.0), 2),
        use_units=round(float(doc.get("use_units") or 0.0), 2),
        description=doc.get("description"),
        reference=doc.get("reference"),
        created_by=doc.get("created_by"),
        created_at=doc.get("created_at"),
    )


def _parse_ref_date(as_of_date: Optional[str]) -> date:
    if not as_of_date:
        return date.today()
    try:
        return date.fromisoformat(as_of_date[:10])
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="as_of_date must be YYYY-MM-DD",
        )


def _resolve_card_oid(card_id: str) -> ObjectId:
    try:
        return ObjectId(card_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid card id")


@router.get("/alerts", response_model=List[CreditCardAlertItem])
async def get_credit_card_alerts(
    days: int = Query(default=2, ge=0, le=31),
    as_of_date: Optional[str] = None,
    billing_month: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[CreditCardAlertItem]:
    """Return 2-day advance alerts for upcoming Bill Dates, Pay Dates & unpaid overdue bills."""
    await ensure_screenshot_cards_seeded(db)
    ref_date = _parse_ref_date(as_of_date)
    current_ym = ref_date.strftime("%Y-%m")
    target_ym = billing_month or current_ym

    cards = (
        await db.credit_cards.find({"is_active": True})
        .sort([("display_order", 1), ("card_label", 1)])
        .to_list(length=500)
    )
    month_docs = await db.credit_card_months.find({"billing_month": target_ym}).to_list(length=1000)
    month_map = {str(m["card_id"]): m for m in month_docs}

    # If inspecting current month which has no entries yet, check latest prior unpaid month too
    prior_map: dict[str, dict] = {}
    if not month_docs and not billing_month:
        latest_months = (
            await db.credit_card_months.find({})
            .sort([("billing_month", -1)])
            .to_list(length=1000)
        )
        for m in latest_months:
            cid = str(m["card_id"])
            if cid not in prior_map:
                prior_map[cid] = m

    alerts: List[CreditCardAlertItem] = []
    for c in cards:
        cid = str(c["_id"])
        curr_snap = month_map.get(cid)
        out = build_credit_card_out(
            c, curr_snap, target_ym, ref_date, alert_days=days
        )
        prior_snap = None if curr_snap else prior_map.get(cid)
        prior_out = (
            build_credit_card_out(c, prior_snap, prior_snap["billing_month"], ref_date, alert_days=days)
            if prior_snap
            else None
        )

        # 1. Payment Due Date within next `days` (default 2 days before!)
        if out.pay_alert_soon:
            due_val = out.balance_due if curr_snap else (prior_out.balance_due if prior_out else 0.0)
            bill_val = out.bill_amount if curr_snap else (prior_out.bill_amount if prior_out else 0.0)
            amt_val = due_val if due_val > 0 else bill_val
            amt_label = "Due" if due_val > 0 else "Bill"
            amt_txt = f" | {amt_label}: ₹{amt_val:,.0f}"
            alerts.append(
                CreditCardAlertItem(
                    card_id=out.id,
                    card_label=out.card_label,
                    bank_name=out.bank_name,
                    holder_name=out.holder_name,
                    cycle_code=out.cycle_code,
                    alert_type="PAY_DATE",
                    severity="DUE_TODAY" if out.days_to_pay == 0 else "ALERT_SOON",
                    target_date=out.next_pay_date,
                    days_remaining=out.days_to_pay,
                    billing_month=(
                        prior_out.billing_month
                        if (not curr_snap and prior_out and prior_out.balance_due > 0)
                        else out.billing_month
                    ),
                    bill_amount=bill_val,
                    balance_due=due_val,
                    use_value=out.use_value,
                    is_paid=out.is_paid,
                    message=(
                        f"{out.card_label} Pay Date {'TODAY' if out.days_to_pay == 0 else f'in {out.days_to_pay}d'} "
                        f"({out.next_pay_date}){amt_txt}"
                    ),
                )
            )

        # 2. Bill Generation Date within next `days` (default 2 days before!)
        if out.bill_alert_soon:
            use_val = out.use_value if curr_snap else (prior_out.use_value if prior_out else 0.0)
            bill_val = out.bill_amount if curr_snap else (prior_out.bill_amount if prior_out else 0.0)
            due_val = out.balance_due if curr_snap else (prior_out.balance_due if prior_out else 0.0)
            amt_part = f" | Due: ₹{due_val:,.0f}" if due_val > 0 else f" | Bill: ₹{bill_val:,.0f}"
            use_txt = f" | Use: {use_val:g}" if use_val > 0 else ""
            alerts.append(
                CreditCardAlertItem(
                    card_id=out.id,
                    card_label=out.card_label,
                    bank_name=out.bank_name,
                    holder_name=out.holder_name,
                    cycle_code=out.cycle_code,
                    alert_type="BILL_DATE",
                    severity="DUE_TODAY" if out.days_to_bill == 0 else "ALERT_SOON",
                    target_date=out.next_bill_date,
                    days_remaining=out.days_to_bill,
                    billing_month=out.billing_month,
                    bill_amount=bill_val,
                    balance_due=due_val,
                    use_value=use_val,
                    is_paid=out.is_paid,
                    message=(
                        f"{out.card_label} Bill Date {'TODAY' if out.days_to_bill == 0 else f'in {out.days_to_bill}d'} "
                        f"({out.next_bill_date}){amt_part}{use_txt}"
                    ),
                )
            )

        # 3. Overdue unpaid bill from current or prior month
        overdue_src = out if out.is_overdue else (prior_out if prior_out and prior_out.is_overdue else None)
        if overdue_src and not out.pay_alert_soon:
            prev_p = previous_occurrence(overdue_src.pay_day, ref_date)
            overdue_days = (prev_p - ref_date).days  # negative
            alerts.append(
                CreditCardAlertItem(
                    card_id=overdue_src.id,
                    card_label=overdue_src.card_label,
                    bank_name=overdue_src.bank_name,
                    holder_name=overdue_src.holder_name,
                    cycle_code=overdue_src.cycle_code,
                    alert_type="OVERDUE_PAY",
                    severity="OVERDUE",
                    target_date=prev_p.isoformat(),
                    days_remaining=overdue_days,
                    billing_month=overdue_src.billing_month,
                    bill_amount=overdue_src.bill_amount,
                    balance_due=overdue_src.balance_due,
                    use_value=overdue_src.use_value,
                    is_paid=overdue_src.is_paid,
                    message=(
                        f"{overdue_src.card_label} Unpaid ₹{overdue_src.balance_due:,.0f} ({overdue_src.month_label}) — "
                        f"Pay Date {prev_p.isoformat()} ({abs(overdue_days)}d ago)"
                    ),
                )
            )

    alerts.sort(key=lambda a: (a.days_remaining, 0 if a.alert_type != "BILL_DATE" else 1, a.card_label))
    return alerts


@router.get("", response_model=CreditCardBoardResponse)
async def list_credit_cards(
    billing_month: Optional[str] = None,
    search: Optional[str] = None,
    status_filter: Literal["ALL", "PAID", "UNPAID", "ALERT_2D", "FLAGGED", "ACTIVE", "INACTIVE"] = "ALL",
    as_of_date: Optional[str] = None,
    alert_days: int = Query(default=2, ge=0, le=31),
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CreditCardBoardResponse:
    """List all credit cards for the chosen billing month with search, totals, & 2-day alerts."""
    await ensure_screenshot_cards_seeded(db)
    ref_date = _parse_ref_date(as_of_date)
    current_ym = ref_date.strftime("%Y-%m")

    distinct_months = await db.credit_card_months.distinct("billing_month")
    avail_set = set(distinct_months) | {current_ym}
    available_months = sorted(avail_set, reverse=True)

    selected_month = billing_month or (
        "2026-11" if (current_ym not in distinct_months and "2026-11" in distinct_months) else current_ym
    )

    cards = (
        await db.credit_cards.find({})
        .sort([("display_order", 1), ("card_label", 1)])
        .to_list(length=500)
    )
    month_docs = await db.credit_card_months.find({"billing_month": selected_month}).to_list(length=1000)
    month_map = {str(m["card_id"]): m for m in month_docs}
    days_window = alert_days if isinstance(alert_days, int) else 2

    items: List[CreditCardOut] = []
    q = (search or "").strip().lower()
    for c in cards:
        snap = month_map.get(str(c["_id"]))
        out = build_credit_card_out(c, snap, selected_month, ref_date, alert_days=days_window)

        if q:
            haystack = " ".join(
                [
                    out.card_label,
                    out.bank_name,
                    out.last4,
                    out.holder_name,
                    out.cycle_code,
                    out.cycle_tag or "",
                    out.notes or "",
                    out.remarks or "",
                ]
            ).lower()
            if q not in haystack:
                continue

        if status_filter == "PAID" and not out.is_paid:
            continue
        elif status_filter == "UNPAID" and (out.is_paid or out.balance_due <= 0):
            continue
        elif status_filter == "ALERT_2D" and not (out.bill_alert_soon or out.pay_alert_soon or out.is_overdue):
            continue
        elif status_filter == "FLAGGED" and not out.is_flagged:
            continue
        elif status_filter == "ACTIVE" and not out.is_active:
            continue
        elif status_filter == "INACTIVE" and out.is_active:
            continue

        items.append(out)

    summary = CreditCardSummary(
        card_count=len(items),
        active_count=sum(1 for x in items if x.is_active),
        flagged_count=sum(1 for x in items if x.is_flagged),
        paid_count=sum(1 for x in items if x.is_paid),
        unpaid_count=sum(1 for x in items if not x.is_paid and x.balance_due > 0),
        total_bill_amount=round(sum(x.bill_amount for x in items), 2),
        total_paid_amount=round(sum(x.paid_amount for x in items), 2),
        total_balance_due=round(sum(x.balance_due for x in items), 2),
        total_use_value=round(sum(x.use_value for x in items), 2),
        alert_2d_count=sum(1 for x in items if x.bill_alert_soon or x.pay_alert_soon or x.is_overdue),
    )

    return CreditCardBoardResponse(
        billing_month=selected_month,
        month_label=format_month_label(selected_month),
        available_months=available_months,
        as_of_date=ref_date.isoformat(),
        summary=summary,
        items=items,
    )


@router.post("", response_model=CreditCardOut, status_code=status.HTTP_201_CREATED)
async def create_credit_card(
    payload: CreditCardCreate,
    billing_month: Optional[str] = None,
    initial_bill_amount: float = 0.0,
    initial_use_value: float = 0.0,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CreditCardOut:
    """Add a new credit card (Admin only)."""
    now = datetime.now(timezone.utc)
    label = payload.card_label.strip()
    doc = {
        "card_label": label,
        "bank_name": payload.bank_name.strip(),
        "last4": payload.last4.strip(),
        "holder_name": payload.holder_name.strip(),
        "cycle_tag": payload.cycle_tag.strip() if payload.cycle_tag else None,
        "bill_day": payload.bill_day,
        "pay_day": payload.pay_day,
        "credit_limit": float(payload.credit_limit or 0.0),
        "default_swap_limit": float(payload.default_swap_limit or 0.0),
        "is_flagged": payload.is_flagged,
        "is_active": payload.is_active,
        "display_order": payload.display_order,
        "notes": payload.notes.strip() if payload.notes else None,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.credit_cards.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Credit card '{label}' already exists",
        )
    ym = billing_month or date.today().strftime("%Y-%m")
    month_doc = None
    if initial_bill_amount > 0 or initial_use_value > 0:
        month_doc = {
            "card_id": res.inserted_id,
            "billing_month": ym,
            "bill_amount": float(initial_bill_amount),
            "paid_amount": 0.0,
            "use_value": float(initial_use_value),
            "is_paid": False,
            "paid_date": None,
            "remarks": None,
            "updated_at": now,
        }
        await db.credit_card_months.insert_one(month_doc)
    created = await db.credit_cards.find_one({"_id": res.inserted_id})
    return build_credit_card_out(created, month_doc, ym, date.today())


@router.patch("/{card_id}", response_model=CreditCardOut)
async def update_credit_card(
    card_id: str,
    payload: CreditCardUpdate,
    billing_month: Optional[str] = None,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CreditCardOut:
    """Update credit card details, bill_day, pay_day, holder, or flag (Admin only)."""
    oid = _resolve_card_oid(card_id)
    updates: dict = {}
    if payload.card_label is not None:
        updates["card_label"] = payload.card_label.strip()
    if payload.bank_name is not None:
        updates["bank_name"] = payload.bank_name.strip()
    if payload.last4 is not None:
        updates["last4"] = payload.last4.strip()
    if payload.holder_name is not None:
        updates["holder_name"] = payload.holder_name.strip()
    if payload.cycle_tag is not None:
        updates["cycle_tag"] = payload.cycle_tag.strip() or None
    if payload.bill_day is not None:
        updates["bill_day"] = payload.bill_day
    if payload.pay_day is not None:
        updates["pay_day"] = payload.pay_day
    if payload.credit_limit is not None:
        updates["credit_limit"] = payload.credit_limit
    if payload.default_swap_limit is not None:
        updates["default_swap_limit"] = payload.default_swap_limit
    if payload.is_flagged is not None:
        updates["is_flagged"] = payload.is_flagged
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    if payload.display_order is not None:
        updates["display_order"] = payload.display_order
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip() or None

    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    updates["updated_at"] = datetime.now(timezone.utc)
    try:
        updated = await db.credit_cards.find_one_and_update(
            {"_id": oid}, {"$set": updates}, return_document=True
        )
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="Card label already exists")
    if not updated:
        raise HTTPException(status_code=404, detail="Credit card not found")

    if "card_label" in updates:
        await db.credit_card_transactions.update_many(
            {"card_id": oid}, {"$set": {"card_label": updated["card_label"]}}
        )
    ym = billing_month or date.today().strftime("%Y-%m")
    month_doc = await db.credit_card_months.find_one({"card_id": oid, "billing_month": ym})
    return build_credit_card_out(updated, month_doc, ym, date.today())


@router.put("/{card_id}/month", response_model=CreditCardOut)
async def upsert_month_snapshot(
    card_id: str,
    payload: MonthSnapshotUpdate,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CreditCardOut:
    """Create or update monthly Bill Amount, Paid Amount, Use value, or Paid status."""
    oid = _resolve_card_oid(card_id)
    card = await db.credit_cards.find_one({"_id": oid})
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")

    existing = await db.credit_card_months.find_one(
        {"card_id": oid, "billing_month": payload.billing_month}
    )
    bill_amount = (
        float(payload.bill_amount)
        if payload.bill_amount is not None
        else float((existing or {}).get("bill_amount") or 0.0)
    )
    use_value = (
        float(payload.use_value)
        if payload.use_value is not None
        else float((existing or {}).get("use_value") or 0.0)
    )
    paid_amount = (
        float(payload.paid_amount)
        if payload.paid_amount is not None
        else float((existing or {}).get("paid_amount") or 0.0)
    )
    is_paid = (
        bool(payload.is_paid)
        if payload.is_paid is not None
        else bool((existing or {}).get("is_paid", False))
    )
    paid_date = payload.paid_date if payload.paid_date is not None else (existing or {}).get("paid_date")

    # Sync paid_amount cleanly when Admin marks Paid/Unpaid explicitly without overriding explicit paid_amount
    if payload.is_paid is True and payload.paid_amount is None:
        paid_amount = bill_amount
        if not paid_date:
            paid_date = date.today().isoformat()
    elif payload.is_paid is False and payload.paid_amount is None:
        paid_amount = 0.0
        paid_date = None
    elif payload.paid_amount is not None and payload.is_paid is None:
        is_paid = bill_amount > 0 and paid_amount >= bill_amount
        if is_paid and not paid_date:
            paid_date = date.today().isoformat()

    now = datetime.now(timezone.utc)
    update_doc = {
        "card_id": oid,
        "billing_month": payload.billing_month,
        "bill_amount": round(bill_amount, 2),
        "paid_amount": round(paid_amount, 2),
        "use_value": round(use_value, 2),
        "is_paid": is_paid,
        "paid_date": paid_date,
        "remarks": payload.remarks.strip() if payload.remarks is not None else (existing or {}).get("remarks"),
        "updated_at": now,
    }
    await db.credit_card_months.update_one(
        {"card_id": oid, "billing_month": payload.billing_month},
        {"$set": update_doc},
        upsert=True,
    )
    saved = await db.credit_card_months.find_one(
        {"card_id": oid, "billing_month": payload.billing_month}
    )
    return build_credit_card_out(card, saved, payload.billing_month, date.today())


@router.get("/{card_id}/transactions", response_model=List[CreditCardTxOut])
async def list_card_transactions(
    card_id: str,
    billing_month: Optional[str] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[CreditCardTxOut]:
    """List usage & payment transactions for a credit card (latest first)."""
    oid = _resolve_card_oid(card_id)
    query: dict = {"card_id": oid}
    if billing_month:
        query["billing_month"] = billing_month
    docs = (
        await db.credit_card_transactions.find(query)
        .sort([("tx_date", -1), ("created_at", -1), ("_id", -1)])
        .to_list(length=500)
    )
    return [_serialize_tx(d) for d in docs]


@router.post("/{card_id}/transactions", response_model=CreditCardTxOut, status_code=status.HTTP_201_CREATED)
async def add_card_transaction(
    card_id: str,
    payload: CreditCardTxCreate,
    user: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CreditCardTxOut:
    """Log a credit card Use / Swap, Payment, or Bill Adjustment and update the month snapshot."""
    oid = _resolve_card_oid(card_id)
    card = await db.credit_cards.find_one({"_id": oid})
    if not card:
        raise HTTPException(status_code=404, detail="Credit card not found")

    now = datetime.now(timezone.utc)
    tx_doc = {
        "card_id": oid,
        "card_label": card["card_label"],
        "billing_month": payload.billing_month,
        "tx_date": payload.tx_date.isoformat(),
        "tx_type": payload.tx_type,
        "amount": round(float(payload.amount or 0.0), 2),
        "use_units": round(float(payload.use_units or 0.0), 2),
        "description": payload.description.strip() if payload.description else None,
        "reference": payload.reference.strip() if payload.reference else None,
        "created_by": user.get("full_name") or user.get("username"),
        "created_at": now,
    }
    res = await db.credit_card_transactions.insert_one(tx_doc)

    # Reflect transaction on monthly snapshot
    existing = await db.credit_card_months.find_one(
        {"card_id": oid, "billing_month": payload.billing_month}
    )
    bill_amt = float((existing or {}).get("bill_amount") or 0.0)
    paid_amt = float((existing or {}).get("paid_amount") or 0.0)
    use_val = float((existing or {}).get("use_value") or 0.0)
    is_paid = bool((existing or {}).get("is_paid", False))
    paid_date = (existing or {}).get("paid_date")

    if payload.tx_type == "USE":
        bill_amt += float(payload.amount or 0.0)
        use_val += float(payload.use_units or 0.0)
        if bill_amt > paid_amt:
            is_paid = False
    elif payload.tx_type == "PAYMENT":
        paid_amt += float(payload.amount or 0.0)
        if bill_amt <= 0 or paid_amt >= bill_amt:
            is_paid = True
        paid_date = payload.tx_date.isoformat()
    elif payload.tx_type == "BILL_ADJUST":
        bill_amt += float(payload.amount or 0.0)
        use_val += float(payload.use_units or 0.0)
        if bill_amt > paid_amt:
            is_paid = False

    await db.credit_card_months.update_one(
        {"card_id": oid, "billing_month": payload.billing_month},
        {
            "$set": {
                "card_id": oid,
                "billing_month": payload.billing_month,
                "bill_amount": round(bill_amt, 2),
                "paid_amount": round(paid_amt, 2),
                "use_value": round(use_val, 2),
                "is_paid": is_paid,
                "paid_date": paid_date,
                "updated_at": now,
            }
        },
        upsert=True,
    )
    created = await db.credit_card_transactions.find_one({"_id": res.inserted_id})
    return _serialize_tx(created)


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_card_transaction(
    tx_id: str,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Delete a logged credit card transaction and reverse its effect on the monthly snapshot."""
    oid = _resolve_card_oid(tx_id)
    tx = await db.credit_card_transactions.find_one({"_id": oid})
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")

    await db.credit_card_transactions.delete_one({"_id": oid})
    snap = await db.credit_card_months.find_one(
        {"card_id": tx["card_id"], "billing_month": tx["billing_month"]}
    )
    if snap:
        bill_amt = float(snap.get("bill_amount") or 0.0)
        paid_amt = float(snap.get("paid_amount") or 0.0)
        use_val = float(snap.get("use_value") or 0.0)
        if tx["tx_type"] in ("USE", "BILL_ADJUST"):
            bill_amt = max(0.0, bill_amt - float(tx.get("amount") or 0.0))
            use_val = max(0.0, use_val - float(tx.get("use_units") or 0.0))
        elif tx["tx_type"] == "PAYMENT":
            paid_amt = max(0.0, paid_amt - float(tx.get("amount") or 0.0))
        is_paid = bill_amt > 0 and paid_amt >= bill_amt
        await db.credit_card_months.update_one(
            {"_id": snap["_id"]},
            {
                "$set": {
                    "bill_amount": round(bill_amt, 2),
                    "paid_amount": round(paid_amt, 2),
                    "use_value": round(use_val, 2),
                    "is_paid": is_paid,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credit_card(
    card_id: str,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Delete a credit card and its monthly snapshots/transactions (Admin only)."""
    oid = _resolve_card_oid(card_id)
    res = await db.credit_cards.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Credit card not found")
    await db.credit_card_months.delete_many({"card_id": oid})
    await db.credit_card_transactions.delete_many({"card_id": oid})
