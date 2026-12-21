"""Schemas and calculation helpers for Own-Fleet Trips, Cycles, Expenses & Vehicle P&L."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

ExpenseCategory = Literal[
    "EMI",
    "INSURANCE",
    "GPS",
    "SERVICE",
    "REPAIR",
    "PERMIT_TAX",
    "OTHER",
]


def _clean_upper(v: str) -> str:
    return " ".join(v.strip().split()).upper().replace(" ", "")


def _parse_date(val) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _date_iso(val: Optional[date]) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val)[:10]


class DrAdvanceTranche(BaseModel):
    """Single driver route advance / diesel / cash tranche."""

    amount: float
    pay_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=250)


class OwnTripCreate(BaseModel):
    """Create an owned-vehicle trip."""

    vehicle_no: str = Field(..., min_length=4, max_length=24)
    financial_year: str = Field(default="2026-27", min_length=4, max_length=16)
    s_no: Optional[int] = Field(default=None, ge=1)
    trip_date: date
    from_location: str = Field(..., min_length=2, max_length=100)
    to_location: str = Field(..., min_length=2, max_length=100)
    transporter_id: Optional[str] = None
    transporter_name: Optional[str] = Field(default=None, max_length=120)
    fair: float = Field(..., ge=0)
    comi_ext: float = Field(default=0.0, ge=0)
    advance: float = Field(default=0.0, ge=0)
    adv_pay_date: Optional[date] = None
    dr_advance_tranches: List[DrAdvanceTranche] = Field(default_factory=list)
    uria: float = Field(default=0.0, ge=0)
    toll_ext: float = Field(default=0.0, ge=0)

    @field_validator("vehicle_no")
    @classmethod
    def norm_vehicle(cls, v: str) -> str:
        return _clean_upper(v)

    @field_validator("from_location", "to_location")
    @classmethod
    def norm_loc(cls, v: str) -> str:
        return " ".join(v.strip().split())


class OwnTripUpdate(BaseModel):
    """Update an owned-vehicle trip."""

    trip_date: Optional[date] = None
    from_location: Optional[str] = Field(default=None, min_length=2, max_length=100)
    to_location: Optional[str] = Field(default=None, min_length=2, max_length=100)
    transporter_id: Optional[str] = None
    transporter_name: Optional[str] = Field(default=None, max_length=120)
    fair: Optional[float] = Field(default=None, ge=0)
    comi_ext: Optional[float] = Field(default=None, ge=0)
    advance: Optional[float] = Field(default=None, ge=0)
    adv_pay_date: Optional[date] = None
    dr_advance_tranches: Optional[List[DrAdvanceTranche]] = None
    uria: Optional[float] = Field(default=None, ge=0)
    toll_ext: Optional[float] = Field(default=None, ge=0)


class AddDrAdvanceRequest(BaseModel):
    """Append a driver advance tranche."""

    amount: float
    pay_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=250)


class OwnTripOut(BaseModel):
    """Serialized owned-vehicle trip."""

    id: str
    vehicle_id: Optional[str] = None
    vehicle_no: str
    financial_year: str
    s_no: int
    trip_date: date
    from_location: str
    to_location: str
    transporter_id: Optional[str] = None
    transporter_name: str
    fair: float
    comi_ext: float
    advance: float
    balance: float
    adv_pay_date: Optional[date] = None
    dr_advance_tranches: List[DrAdvanceTranche]
    dr_advance_total: float
    uria: float
    toll_ext: float
    trip_profit_loss: float
    round_trip_cycle_id: Optional[str] = None
    cycle_label: Optional[str] = None
    created_at: Optional[datetime] = None


class RoundTripCycleCreate(BaseModel):
    """Create a round-trip odometer & Driver +/- settlement cycle."""

    vehicle_no: str = Field(..., min_length=4, max_length=24)
    financial_year: str = Field(default="2026-27", min_length=4, max_length=16)
    cycle_label: str = Field(..., min_length=1, max_length=40)
    trip_ids: List[str] = Field(..., min_length=1)
    start_km: int = Field(..., ge=0)
    end_km: int = Field(..., ge=0)
    km_rate: Optional[float] = Field(default=None, ge=0)
    diesel_deduction: float = Field(default=0.0, ge=0)
    adjustment_amount: float = Field(default=0.0)
    settlement_note: Optional[str] = Field(default=None, max_length=250)
    paid_amount: Optional[float] = Field(default=None, ge=0)
    paid_date: Optional[date] = None

    @field_validator("vehicle_no")
    @classmethod
    def norm_vehicle(cls, v: str) -> str:
        return _clean_upper(v)


class RoundTripCycleUpdate(BaseModel):
    """Update a round-trip cycle."""

    cycle_label: Optional[str] = Field(default=None, min_length=1, max_length=40)
    trip_ids: Optional[List[str]] = None
    start_km: Optional[int] = Field(default=None, ge=0)
    end_km: Optional[int] = Field(default=None, ge=0)
    km_rate: Optional[float] = Field(default=None, ge=0)
    diesel_deduction: Optional[float] = Field(default=None, ge=0)
    adjustment_amount: Optional[float] = None
    settlement_note: Optional[str] = Field(default=None, max_length=250)
    paid_amount: Optional[float] = Field(default=None, ge=0)
    paid_date: Optional[date] = None


class RoundTripCycleOut(BaseModel):
    """Serialized round-trip cycle."""

    id: str
    vehicle_no: str
    financial_year: str
    cycle_label: str
    trip_ids: List[str]
    trip_s_nos: List[int] = Field(default_factory=list)
    start_km: int
    end_km: int
    total_km: int
    km_rate: float
    km_amount: float
    diesel_deduction: float
    adjustment_amount: float
    driver_settlement_amount: float
    settlement_note: Optional[str] = None
    paid_amount: Optional[float] = None
    paid_date: Optional[date] = None
    created_at: Optional[datetime] = None


class VehicleExpenseCreate(BaseModel):
    """Create an EMI or vehicle overhead expense."""

    vehicle_no: str = Field(..., min_length=4, max_length=24)
    financial_year: str = Field(default="2026-27", min_length=4, max_length=16)
    expense_date: date
    category: ExpenseCategory
    description: str = Field(..., min_length=2, max_length=200)
    amount: float = Field(..., ge=0)

    @field_validator("vehicle_no")
    @classmethod
    def norm_vehicle(cls, v: str) -> str:
        return _clean_upper(v)


class VehicleExpenseOut(BaseModel):
    """Serialized vehicle expense."""

    id: str
    vehicle_no: str
    financial_year: str
    expense_date: date
    category: ExpenseCategory
    description: str
    amount: float
    created_at: Optional[datetime] = None


class VehicleBaselineUpsert(BaseModel):
    """Upsert carried-forward FY baseline (e.g., 2025-26 in P&L3628)."""

    vehicle_no: str = Field(..., min_length=4, max_length=24)
    financial_year: str = Field(..., min_length=4, max_length=16)
    fair_total: float = 0.0
    comi_ext_total: float = 0.0
    advance_total: float = 0.0
    balance_total: float = 0.0
    dr_advance_total: float = 0.0
    uria_total: float = 0.0
    toll_ext_total: float = 0.0
    emi_total: float = 0.0
    emi_count: int = 0
    driver_plus_minus_total: float = 0.0
    overheads_total: float = 0.0

    @field_validator("vehicle_no")
    @classmethod
    def norm_vehicle(cls, v: str) -> str:
        return _clean_upper(v)


class VehicleBaselineOut(BaseModel):
    """Serialized FY baseline."""

    id: str
    vehicle_no: str
    financial_year: str
    fair_total: float
    comi_ext_total: float
    advance_total: float
    balance_total: float
    dr_advance_total: float
    uria_total: float
    toll_ext_total: float
    emi_total: float
    emi_count: int
    driver_plus_minus_total: float
    overheads_total: float
    net_profit_loss: float


class DriverReportSummary(BaseModel):
    trip_count: int = 0
    cycle_count: int = 0
    months_count: int = 0
    total_km: int = 0
    km_amount: float = 0.0
    dr_advance_total: float = 0.0
    uria_total: float = 0.0
    toll_ext_total: float = 0.0
    diesel_deduction_total: float = 0.0
    adjustment_total: float = 0.0
    driver_settlement_total: float = 0.0
    paid_amount_total: float = 0.0
    pending_settlement_total: float = 0.0
    monthly_salary_total: float = 0.0


class DriverMonthlyRow(BaseModel):
    month: str
    month_label: str
    vehicle_no: str
    driver_id: Optional[str] = None
    driver_name: str
    driver_phone: Optional[str] = None
    monthly_salary: float = 0.0
    trip_count: int = 0
    cycle_count: int = 0
    total_km: int = 0
    km_amount: float = 0.0
    dr_advance_total: float = 0.0
    uria_total: float = 0.0
    toll_ext_total: float = 0.0
    diesel_deduction: float = 0.0
    adjustment_amount: float = 0.0
    driver_settlement_amount: float = 0.0
    paid_amount: float = 0.0
    pending_amount: float = 0.0


class DriverTripRow(BaseModel):
    trip_id: str
    s_no: int
    trip_date: date
    month: str
    vehicle_no: str
    driver_id: Optional[str] = None
    driver_name: str
    from_location: str
    to_location: str
    transporter_name: str
    fair: float = 0.0
    dr_advance_total: float = 0.0
    dr_advance_tranches: List[DrAdvanceTranche] = Field(default_factory=list)
    uria: float = 0.0
    toll_ext: float = 0.0
    cycle_id: Optional[str] = None
    cycle_label: Optional[str] = None
    is_cycle_closing_trip: bool = False
    cycle_total_km: int = 0
    cycle_km_amount: float = 0.0
    cycle_diesel_deduction: float = 0.0
    cycle_adjustment_amount: float = 0.0
    cycle_driver_settlement: Optional[float] = None
    settlement_note: Optional[str] = None
    paid_amount: Optional[float] = None
    paid_date: Optional[date] = None


class DriverReportResponse(BaseModel):
    financial_year: str
    available_months: List[str] = Field(default_factory=list)
    summary: DriverReportSummary
    monthly_rows: List[DriverMonthlyRow] = Field(default_factory=list)
    trip_rows: List[DriverTripRow] = Field(default_factory=list)


class PnLSummaryBlock(BaseModel):
    """P&L totals for a financial year or cumulative Till Today."""

    label: str
    trip_count: int = 0
    fair_total: float = 0.0
    comi_ext_total: float = 0.0
    advance_total: float = 0.0
    balance_total: float = 0.0
    dr_advance_total: float = 0.0
    uria_total: float = 0.0
    toll_ext_total: float = 0.0
    trip_profit_loss_total: float = 0.0
    emi_total: float = 0.0
    emi_count: float = 0.0
    driver_plus_minus_total: float = 0.0
    overheads_total: float = 0.0
    net_profit_loss: float = 0.0


class VehiclePnLResponse(BaseModel):
    """Complete vehicle-wise P&L response."""

    vehicle_no: str
    monthly_emi: Optional[float] = None
    km_rate: float = 18.0
    selected_fy: PnLSummaryBlock
    till_today: PnLSummaryBlock
    by_fy: List[PnLSummaryBlock]
    expense_breakdown: dict


def compute_own_trip_fields(
    fair: float,
    comi_ext: float,
    advance: float,
    dr_tranches: List[DrAdvanceTranche],
    uria: float,
    toll_ext: float,
) -> dict:
    """Compute server-authoritative Balance, Dr Advance total, and Trip Profit/loss."""
    fair = round(float(fair), 2)
    comi_ext = round(float(comi_ext), 2)
    advance = round(float(advance), 2)
    balance = round(fair - comi_ext - advance, 2)

    tranches_mongo = []
    dr_total = 0.0
    for t in dr_tranches:
        amt = round(float(t.amount), 2)
        dr_total += amt
        tranches_mongo.append(
            {
                "amount": amt,
                "pay_date": _date_iso(t.pay_date),
                "notes": t.notes,
            }
        )
    dr_total = round(dr_total, 2)
    uria = round(float(uria), 2)
    toll_ext = round(float(toll_ext), 2)
    trip_pl = round(fair - comi_ext - dr_total - uria - toll_ext, 2)

    return {
        "fair": fair,
        "comi_ext": comi_ext,
        "advance": advance,
        "balance": balance,
        "dr_advance_tranches": tranches_mongo,
        "dr_advance_total": dr_total,
        "uria": uria,
        "toll_ext": toll_ext,
        "trip_profit_loss": trip_pl,
    }


def compute_cycle_fields(
    start_km: int,
    end_km: int,
    km_rate: float,
    diesel_deduction: float,
    adjustment_amount: float,
) -> dict:
    """Compute Total KM, KM*, and Driver +/- = KM* - Diesel + Adjustments."""
    total_km = max(0, int(end_km) - int(start_km))
    km_rate = round(float(km_rate), 2)
    km_amount = round(total_km * km_rate, 2)
    diesel_deduction = round(float(diesel_deduction), 2)
    adjustment_amount = round(float(adjustment_amount), 2)
    driver_settlement = round(km_amount - diesel_deduction + adjustment_amount, 2)
    return {
        "start_km": int(start_km),
        "end_km": int(end_km),
        "total_km": total_km,
        "km_rate": km_rate,
        "km_amount": km_amount,
        "diesel_deduction": diesel_deduction,
        "adjustment_amount": adjustment_amount,
        "driver_settlement_amount": driver_settlement,
    }


def serialize_own_trip(doc: dict) -> OwnTripOut:
    tranches = [
        DrAdvanceTranche(
            amount=t["amount"],
            pay_date=_parse_date(t.get("pay_date")),
            notes=t.get("notes"),
        )
        for t in doc.get("dr_advance_tranches", [])
    ]
    return OwnTripOut(
        id=str(doc["_id"]),
        vehicle_id=str(doc["vehicle_id"]) if doc.get("vehicle_id") else None,
        vehicle_no=doc["vehicle_no"],
        financial_year=doc["financial_year"],
        s_no=doc["s_no"],
        trip_date=_parse_date(doc["trip_date"]),
        from_location=doc["from_location"],
        to_location=doc["to_location"],
        transporter_id=str(doc["transporter_id"])
        if doc.get("transporter_id")
        else None,
        transporter_name=doc["transporter_name"],
        fair=doc["fair"],
        comi_ext=doc["comi_ext"],
        advance=doc["advance"],
        balance=doc["balance"],
        adv_pay_date=_parse_date(doc.get("adv_pay_date")),
        dr_advance_tranches=tranches,
        dr_advance_total=doc["dr_advance_total"],
        uria=doc["uria"],
        toll_ext=doc["toll_ext"],
        trip_profit_loss=doc["trip_profit_loss"],
        round_trip_cycle_id=str(doc["round_trip_cycle_id"])
        if doc.get("round_trip_cycle_id")
        else None,
        cycle_label=doc.get("cycle_label"),
        created_at=doc.get("created_at"),
    )


def serialize_cycle(doc: dict) -> RoundTripCycleOut:
    return RoundTripCycleOut(
        id=str(doc["_id"]),
        vehicle_no=doc["vehicle_no"],
        financial_year=doc["financial_year"],
        cycle_label=doc["cycle_label"],
        trip_ids=[str(tid) for tid in doc.get("trip_ids", [])],
        trip_s_nos=doc.get("trip_s_nos", []),
        start_km=doc["start_km"],
        end_km=doc["end_km"],
        total_km=doc["total_km"],
        km_rate=doc["km_rate"],
        km_amount=doc["km_amount"],
        diesel_deduction=doc["diesel_deduction"],
        adjustment_amount=doc["adjustment_amount"],
        driver_settlement_amount=doc["driver_settlement_amount"],
        settlement_note=doc.get("settlement_note"),
        paid_amount=doc.get("paid_amount"),
        paid_date=_parse_date(doc.get("paid_date")),
        created_at=doc.get("created_at"),
    )


def serialize_expense(doc: dict) -> VehicleExpenseOut:
    return VehicleExpenseOut(
        id=str(doc["_id"]),
        vehicle_no=doc["vehicle_no"],
        financial_year=doc["financial_year"],
        expense_date=_parse_date(doc["expense_date"]),
        category=doc["category"],
        description=doc["description"],
        amount=doc["amount"],
        created_at=doc.get("created_at"),
    )


def serialize_baseline(doc: dict) -> VehicleBaselineOut:
    return VehicleBaselineOut(
        id=str(doc["_id"]),
        vehicle_no=doc["vehicle_no"],
        financial_year=doc["financial_year"],
        fair_total=doc["fair_total"],
        comi_ext_total=doc["comi_ext_total"],
        advance_total=doc["advance_total"],
        balance_total=doc["balance_total"],
        dr_advance_total=doc["dr_advance_total"],
        uria_total=doc["uria_total"],
        toll_ext_total=doc["toll_ext_total"],
        emi_total=doc["emi_total"],
        emi_count=doc["emi_count"],
        driver_plus_minus_total=doc["driver_plus_minus_total"],
        overheads_total=doc["overheads_total"],
        net_profit_loss=doc["net_profit_loss"],
    )
