"""Schemas for Fuel Pump Ledger and Historical Self Vehicle Balances."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

FuelTxType = Literal["CREDIT_PAYMENT", "DIESEL_FILL"]


def _parse_date(val) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


class FuelPumpCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    opening_balance: float = Field(default=0.0)
    notes: Optional[str] = Field(default=None, max_length=300)


class FuelPumpUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    opening_balance: Optional[float] = None
    notes: Optional[str] = Field(default=None, max_length=300)
    is_active: Optional[bool] = None


class FuelPumpOut(BaseModel):
    id: str
    name: str
    opening_balance: float
    qr_image_urls: List[str] = Field(default_factory=list)
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None


class FuelTxCreate(BaseModel):
    tx_date: date
    tx_type: FuelTxType
    vehicle_no: Optional[str] = Field(default=None, max_length=24)
    description: Optional[str] = Field(default=None, max_length=120)
    quantity_liters: float = Field(default=0.0, ge=0)
    credit_amount: float = Field(default=0.0, ge=0)
    diesel_amount: float = Field(default=0.0, ge=0)
    linked_brokerage_trip_id: Optional[str] = None
    linked_own_trip_id: Optional[str] = None

    @field_validator("vehicle_no")
    @classmethod
    def clean_veh(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None
        return " ".join(v.strip().split()).upper().replace(" ", "") or None


class FuelTxOut(BaseModel):
    id: str
    pump_id: str
    tx_date: date
    tx_type: FuelTxType
    description: str
    vehicle_no: Optional[str] = None
    quantity_liters: float
    credit_amount: float
    diesel_amount: float
    running_balance: float
    linked_brokerage_trip_id: Optional[str] = None
    linked_own_trip_id: Optional[str] = None
    created_at: Optional[datetime] = None


class FuelLedgerSummary(BaseModel):
    opening_balance: float = 0.0
    total_liters: float = 0.0
    total_credit: float = 0.0
    total_diesel: float = 0.0
    closing_balance: float = 0.0


class FuelLedgerResponse(BaseModel):
    pump: FuelPumpOut
    items: List[FuelTxOut]
    summary: FuelLedgerSummary


# Self Vehicle Balance schemas
class SelfBalanceCreate(BaseModel):
    s_no: Optional[int] = Field(default=None, ge=1)
    trip_date: date
    vehicle_no: str = Field(..., min_length=4, max_length=24)
    from_location: str = Field(..., min_length=2, max_length=100)
    to_location: str = Field(..., min_length=2, max_length=100)
    transporter_name: str = Field(..., min_length=2, max_length=120)
    fair: float = Field(..., ge=0)
    comi_ext: float = Field(default=0.0, ge=0)
    advance: float = Field(default=0.0, ge=0)
    adv_pay_date: Optional[date] = None
    balance_rcd: float = Field(default=0.0, ge=0)
    receipt_date: Optional[date] = None
    remarks: Optional[str] = Field(default=None, max_length=250)
    is_settled: Optional[bool] = None

    @field_validator("vehicle_no")
    @classmethod
    def clean_veh(cls, v: str) -> str:
        return " ".join(v.strip().split()).upper().replace(" ", "")


class SelfBalanceUpdate(BaseModel):
    trip_date: Optional[date] = None
    vehicle_no: Optional[str] = Field(default=None, min_length=4, max_length=24)
    from_location: Optional[str] = None
    to_location: Optional[str] = None
    transporter_name: Optional[str] = None
    fair: Optional[float] = Field(default=None, ge=0)
    comi_ext: Optional[float] = Field(default=None, ge=0)
    advance: Optional[float] = Field(default=None, ge=0)
    adv_pay_date: Optional[date] = None
    balance_rcd: Optional[float] = Field(default=None, ge=0)
    receipt_date: Optional[date] = None
    remarks: Optional[str] = Field(default=None, max_length=250)
    is_settled: Optional[bool] = None


class SelfBalanceReceiveRequest(BaseModel):
    amount_received: float = Field(..., gt=0)
    receipt_date: date
    remarks: Optional[str] = Field(default=None, max_length=250)
    mark_settled: Optional[bool] = None


class SelfBalanceOut(BaseModel):
    id: str
    s_no: int
    trip_date: date
    vehicle_no: str
    from_location: str
    to_location: str
    transporter_name: str
    fair: float
    comi_ext: float
    advance: float
    balance: float
    adv_pay_date: Optional[date] = None
    balance_rcd: float
    receipt_date: Optional[date] = None
    difference: float
    remarks: Optional[str] = None
    is_settled: bool


class SelfBalanceSummary(BaseModel):
    total_count: int = 0
    open_count: int = 0
    settled_count: int = 0
    total_fair: float = 0.0
    total_balance: float = 0.0
    total_received: float = 0.0
    total_difference: float = 0.0
    open_difference: float = 0.0


class SelfBalanceListResponse(BaseModel):
    items: List[SelfBalanceOut]
    summary: SelfBalanceSummary


def serialize_pump(doc: dict) -> FuelPumpOut:
    return FuelPumpOut(
        id=str(doc["_id"]),
        name=doc["name"],
        opening_balance=float(doc.get("opening_balance", 0.0)),
        qr_image_urls=doc.get("qr_image_urls", []),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
    )


def serialize_fuel_tx(doc: dict) -> FuelTxOut:
    return FuelTxOut(
        id=str(doc["_id"]),
        pump_id=str(doc["pump_id"]),
        tx_date=_parse_date(doc["tx_date"]),
        tx_type=doc["tx_type"],
        description=doc["description"],
        vehicle_no=doc.get("vehicle_no"),
        quantity_liters=float(doc.get("quantity_liters", 0.0)),
        credit_amount=float(doc.get("credit_amount", 0.0)),
        diesel_amount=float(doc.get("diesel_amount", 0.0)),
        running_balance=float(doc.get("running_balance", 0.0)),
        linked_brokerage_trip_id=str(doc["linked_brokerage_trip_id"])
        if doc.get("linked_brokerage_trip_id")
        else None,
        linked_own_trip_id=str(doc["linked_own_trip_id"])
        if doc.get("linked_own_trip_id")
        else None,
        created_at=doc.get("created_at"),
    )


def serialize_self_balance(doc: dict) -> SelfBalanceOut:
    return SelfBalanceOut(
        id=str(doc["_id"]),
        s_no=doc["s_no"],
        trip_date=_parse_date(doc["trip_date"]),
        vehicle_no=doc["vehicle_no"],
        from_location=doc["from_location"],
        to_location=doc["to_location"],
        transporter_name=doc["transporter_name"],
        fair=doc["fair"],
        comi_ext=doc["comi_ext"],
        advance=doc["advance"],
        balance=doc["balance"],
        adv_pay_date=_parse_date(doc.get("adv_pay_date")),
        balance_rcd=doc["balance_rcd"],
        receipt_date=_parse_date(doc.get("receipt_date")),
        difference=doc["difference"],
        remarks=doc.get("remarks"),
        is_settled=doc.get("is_settled", False),
    )
