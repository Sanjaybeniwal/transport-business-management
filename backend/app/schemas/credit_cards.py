"""Pydantic schemas and helpers for Credit Card Manager (uses, bill/pay dates & alerts)."""

import calendar
from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

AlertKind = Literal["PAY_DATE", "BILL_DATE", "OVERDUE_PAY"]
AlertSeverity = Literal["OVERDUE", "DUE_TODAY", "ALERT_SOON"]
CardTxType = Literal["USE", "PAYMENT", "BILL_ADJUST"]
BillStatus = Literal["UNBILLED", "PENDING", "PARTIAL", "PAID"]


def format_cycle_code(bill_day: int, pay_day: int) -> str:
    """Format screenshot-style billing cycle code e.g. B-12-P-02."""
    return f"B-{bill_day:02d}-P-{pay_day:02d}"


def format_month_label(ym: str) -> str:
    """Format YYYY-MM into Nov-26 / Dec-26 style label."""
    try:
        year, mon = map(int, ym.split("-"))
        return date(year, mon, 1).strftime("%b-%y")
    except Exception:
        return ym


def _clamped_month_date(year: int, month: int, day_num: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(max(1, day_num), last_day))


def next_occurrence(day_num: int, ref: date) -> date:
    """Return upcoming (or today's) occurrence of day_num >= ref."""
    candidate = _clamped_month_date(ref.year, ref.month, day_num)
    if candidate >= ref:
        return candidate
    if ref.month == 12:
        return _clamped_month_date(ref.year + 1, 1, day_num)
    return _clamped_month_date(ref.year, ref.month + 1, day_num)


def previous_occurrence(day_num: int, ref: date) -> date:
    """Return most recent occurrence of day_num strictly < ref."""
    candidate = _clamped_month_date(ref.year, ref.month, day_num)
    if candidate < ref:
        return candidate
    if ref.month == 1:
        return _clamped_month_date(ref.year - 1, 12, day_num)
    return _clamped_month_date(ref.year, ref.month - 1, day_num)


class CreditCardCreate(BaseModel):
    card_label: str = Field(min_length=2, max_length=32)
    bank_name: str = Field(min_length=2, max_length=40)
    last4: str = Field(min_length=1, max_length=8)
    holder_name: str = Field(default="Sanjay", min_length=1, max_length=60)
    cycle_tag: Optional[str] = Field(default=None, max_length=40)
    bill_day: int = Field(ge=1, le=31)
    pay_day: int = Field(ge=1, le=31)
    credit_limit: float = Field(default=0.0, ge=0)
    default_swap_limit: float = Field(default=0.0, ge=0)
    is_flagged: bool = False
    is_active: bool = True
    display_order: int = 100
    notes: Optional[str] = Field(default=None, max_length=300)


class CreditCardUpdate(BaseModel):
    card_label: Optional[str] = Field(default=None, min_length=2, max_length=32)
    bank_name: Optional[str] = Field(default=None, min_length=2, max_length=40)
    last4: Optional[str] = Field(default=None, min_length=1, max_length=8)
    holder_name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    cycle_tag: Optional[str] = Field(default=None, max_length=40)
    bill_day: Optional[int] = Field(default=None, ge=1, le=31)
    pay_day: Optional[int] = Field(default=None, ge=1, le=31)
    credit_limit: Optional[float] = Field(default=None, ge=0)
    default_swap_limit: Optional[float] = Field(default=None, ge=0)
    is_flagged: Optional[bool] = None
    is_active: Optional[bool] = None
    display_order: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=300)


class MonthSnapshotUpdate(BaseModel):
    billing_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    bill_amount: Optional[float] = Field(default=None, ge=0)
    paid_amount: Optional[float] = Field(default=None, ge=0)
    use_value: Optional[float] = Field(default=None, ge=0)
    is_paid: Optional[bool] = None
    paid_date: Optional[str] = None
    remarks: Optional[str] = Field(default=None, max_length=200)


class CreditCardTxCreate(BaseModel):
    billing_month: str = Field(pattern=r"^\d{4}-\d{2}$")
    tx_date: date
    tx_type: CardTxType
    amount: float = Field(default=0.0, ge=0)
    use_units: float = Field(default=0.0, ge=0)
    description: Optional[str] = Field(default=None, max_length=200)
    reference: Optional[str] = Field(default=None, max_length=80)


class CreditCardTxOut(BaseModel):
    id: str
    card_id: str
    card_label: str
    billing_month: str
    tx_date: str
    tx_type: CardTxType
    amount: float
    use_units: float
    description: Optional[str] = None
    reference: Optional[str] = None
    created_by: Optional[str] = None
    created_at: Optional[datetime] = None


class CreditCardOut(BaseModel):
    id: str
    card_label: str
    bank_name: str
    last4: str
    holder_name: str
    cycle_tag: Optional[str] = None
    bill_day: int
    pay_day: int
    cycle_code: str
    credit_limit: float = 0.0
    default_swap_limit: float = 0.0
    is_flagged: bool = False
    is_active: bool = True
    display_order: int = 0
    notes: Optional[str] = None
    billing_month: str
    month_label: str
    bill_amount: float = 0.0
    paid_amount: float = 0.0
    balance_due: float = 0.0
    use_value: float = 0.0
    is_paid: bool = False
    bill_status: BillStatus = "UNBILLED"
    paid_date: Optional[str] = None
    remarks: Optional[str] = None
    next_bill_date: str
    days_to_bill: int
    next_pay_date: str
    days_to_pay: int
    bill_alert_soon: bool = False
    pay_alert_soon: bool = False
    is_overdue: bool = False


class CreditCardSummary(BaseModel):
    card_count: int
    active_count: int
    flagged_count: int
    paid_count: int
    unpaid_count: int
    total_bill_amount: float
    total_paid_amount: float
    total_balance_due: float
    total_use_value: float
    alert_2d_count: int


class CreditCardBoardResponse(BaseModel):
    billing_month: str
    month_label: str
    available_months: List[str]
    as_of_date: str
    summary: CreditCardSummary
    items: List[CreditCardOut]


class CreditCardAlertItem(BaseModel):
    card_id: str
    card_label: str
    bank_name: str
    holder_name: str
    cycle_code: str
    alert_type: AlertKind
    severity: AlertSeverity
    target_date: str
    days_remaining: int
    billing_month: str
    bill_amount: float
    balance_due: float
    use_value: float
    is_paid: bool
    message: str


def compute_bill_status(bill_amount: float, paid_amount: float, is_paid: bool) -> tuple[float, BillStatus]:
    """Compute remaining balance due and status badge."""
    bill = round(float(bill_amount or 0), 2)
    paid = round(float(paid_amount or 0), 2)
    if is_paid:
        return 0.0, "PAID"
    due = max(0.0, round(bill - paid, 2))
    if bill <= 0:
        return 0.0, "UNBILLED"
    if due <= 0:
        return 0.0, "PAID"
    if paid > 0:
        return due, "PARTIAL"
    return due, "PENDING"


def build_credit_card_out(
    card_doc: dict,
    month_doc: Optional[dict],
    billing_month: str,
    ref_date: date,
    alert_days: int = 2,
) -> CreditCardOut:
    """Assemble enriched CreditCardOut with next Bill/Pay countdowns & 2-day alert flags."""
    bill_day = int(card_doc["bill_day"])
    pay_day = int(card_doc["pay_day"])
    cycle_code = format_cycle_code(bill_day, pay_day)

    nb = next_occurrence(bill_day, ref_date)
    np = next_occurrence(pay_day, ref_date)
    days_to_bill = (nb - ref_date).days
    days_to_pay = (np - ref_date).days

    bill_amount = float((month_doc or {}).get("bill_amount") or 0.0)
    paid_amount = float((month_doc or {}).get("paid_amount") or 0.0)
    use_value = float((month_doc or {}).get("use_value") or 0.0)
    is_paid = bool((month_doc or {}).get("is_paid", False))
    balance_due, bill_status = compute_bill_status(bill_amount, paid_amount, is_paid)

    # Check if an unpaid billed cycle already passed its pay date in this/last month
    prev_p = previous_occurrence(pay_day, ref_date)
    is_overdue = (
        bool(card_doc.get("is_active", True))
        and balance_due > 0
        and not is_paid
        and (ref_date - prev_p).days <= 25
    )

    bill_alert_soon = bool(card_doc.get("is_active", True)) and 0 <= days_to_bill <= alert_days
    pay_alert_soon = (
        bool(card_doc.get("is_active", True))
        and not is_paid
        and (0 <= days_to_pay <= alert_days)
    )

    return CreditCardOut(
        id=str(card_doc["_id"]),
        card_label=card_doc["card_label"],
        bank_name=card_doc["bank_name"],
        last4=card_doc["last4"],
        holder_name=card_doc.get("holder_name", "Sanjay"),
        cycle_tag=card_doc.get("cycle_tag"),
        bill_day=bill_day,
        pay_day=pay_day,
        cycle_code=cycle_code,
        credit_limit=float(card_doc.get("credit_limit") or 0.0),
        default_swap_limit=float(card_doc.get("default_swap_limit") or 0.0),
        is_flagged=bool(card_doc.get("is_flagged", False)),
        is_active=bool(card_doc.get("is_active", True)),
        display_order=int(card_doc.get("display_order") or 0),
        notes=card_doc.get("notes"),
        billing_month=billing_month,
        month_label=format_month_label(billing_month),
        bill_amount=round(bill_amount, 2),
        paid_amount=round(paid_amount, 2),
        balance_due=balance_due,
        use_value=round(use_value, 2),
        is_paid=is_paid or (bill_amount > 0 and balance_due == 0),
        bill_status=bill_status,
        paid_date=(month_doc or {}).get("paid_date"),
        remarks=(month_doc or {}).get("remarks"),
        next_bill_date=nb.isoformat(),
        days_to_bill=days_to_bill,
        next_pay_date=np.isoformat(),
        days_to_pay=days_to_pay,
        bill_alert_soon=bill_alert_soon,
        pay_alert_soon=pay_alert_soon,
        is_overdue=is_overdue,
    )
