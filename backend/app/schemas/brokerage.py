"""Schemas and server-side calculation helpers for Brokerage (#OP / $SP) & Settlements."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

PodStatus = Literal["Pending", "Submitted"]
AdvanceMode = Literal["BANK", "CASH", "UPI", "DIESEL_PUMP", "OTHER"]
SettlementSide = Literal["PARTY_RECEIVABLE", "OPERATOR_PAYABLE"]


class AdvanceTranche(BaseModel):
    """Single advance payment or diesel-linked tranche."""

    amount: float
    pay_date: Optional[date] = None
    mode: AdvanceMode = "BANK"
    pump_tx_id: Optional[str] = None
    reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=300)


class LedgerSideInput(BaseModel):
    """Input fields for either Party Billing ($SP) or Operator Payable (#OP)."""

    fair: float = Field(..., ge=0)
    mamul: float = Field(default=0.0, ge=0)
    advance_tranches: List[AdvanceTranche] = Field(default_factory=list)
    adv_pay_date: Optional[date] = None
    hammali_tds: float = Field(default=0.0)
    pod_status: PodStatus = "Pending"
    pod_date: Optional[date] = None
    bal_pay: float = Field(default=0.0)
    bal_pay_date: Optional[date] = None
    remarks: Optional[str] = Field(default=None, max_length=250)
    difference_note: Optional[str] = Field(default=None, max_length=250)


class LedgerSideOut(BaseModel):
    """Computed ledger side ($SP or #OP)."""

    fair: float
    mamul: float
    advance_tranches: List[AdvanceTranche]
    advance_total: float
    adv_pay_date: Optional[date] = None
    balance: float
    hammali_tds: float
    net_amount: float
    pod_status: PodStatus
    pod_date: Optional[date] = None
    bal_pay: float
    bal_pay_date: Optional[date] = None
    settlement_batch_id: Optional[str] = None
    gap: float
    remarks: Optional[str] = None
    difference_note: Optional[str] = None


class MarginSummary(BaseModel):
    """Brokerage margin breakdown for a trip."""

    freight_diff: float
    mamul_diff: float
    gross_margin: float


class BrokerageTripCreate(BaseModel):
    """Create a unified #OP + $SP brokerage trip."""

    s_no: Optional[int] = Field(default=None, ge=1)
    financial_year: str = Field(default="2026-27", min_length=4, max_length=16)
    trip_date: date
    vehicle_no: str = Field(..., min_length=4, max_length=24)
    from_location: str = Field(..., min_length=2, max_length=100)
    to_location: str = Field(..., min_length=2, max_length=100)
    transporter_id: Optional[str] = None
    transporter_name: Optional[str] = Field(default=None, max_length=120)
    operator_id: Optional[str] = None
    operator_name: Optional[str] = Field(default=None, max_length=120)
    party_billing: LedgerSideInput
    operator_payable: LedgerSideInput

    @field_validator("vehicle_no")
    @classmethod
    def clean_vehicle_no(cls, v: str) -> str:
        return " ".join(v.strip().split()).upper().replace(" ", "")

    @field_validator("from_location", "to_location")
    @classmethod
    def clean_place(cls, v: str) -> str:
        return " ".join(v.strip().split())


class BrokerageTripUpdate(BaseModel):
    """Update fields on an existing brokerage trip."""

    trip_date: Optional[date] = None
    vehicle_no: Optional[str] = Field(default=None, min_length=4, max_length=24)
    from_location: Optional[str] = Field(default=None, min_length=2, max_length=100)
    to_location: Optional[str] = Field(default=None, min_length=2, max_length=100)
    transporter_id: Optional[str] = None
    transporter_name: Optional[str] = Field(default=None, max_length=120)
    operator_id: Optional[str] = None
    operator_name: Optional[str] = Field(default=None, max_length=120)
    party_billing: Optional[LedgerSideInput] = None
    operator_payable: Optional[LedgerSideInput] = None

    @field_validator("vehicle_no")
    @classmethod
    def clean_vehicle_no(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return " ".join(v.strip().split()).upper().replace(" ", "")


class AddAdvanceRequest(BaseModel):
    """Append an advance tranche to either PARTY or OPERATOR side."""

    side: Literal["PARTY", "OPERATOR"]
    amount: float
    pay_date: Optional[date] = None
    mode: AdvanceMode = "BANK"
    pump_tx_id: Optional[str] = None
    reference: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=300)


class PodUpdateRequest(BaseModel):
    """Quick POD status update for a side."""

    side: Literal["PARTY", "OPERATOR"]
    pod_status: PodStatus
    pod_date: Optional[date] = None


class BrokerageTripOut(BaseModel):
    """Full unified brokerage trip response."""

    id: str
    s_no: int
    financial_year: str
    trip_date: date
    vehicle_no: str
    from_location: str
    to_location: str
    transporter_id: Optional[str] = None
    transporter_name: str
    operator_id: Optional[str] = None
    operator_name: str
    party_billing: LedgerSideOut
    operator_payable: LedgerSideOut
    margin: MarginSummary
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SideAggregateTotals(BaseModel):
    fair: float = 0.0
    mamul: float = 0.0
    advance: float = 0.0
    balance: float = 0.0
    hammali_tds: float = 0.0
    net_amount: float = 0.0
    bal_pay: float = 0.0
    gap: float = 0.0
    pod_pending_count: int = 0
    pod_submitted_count: int = 0


class BrokerageSummaryTotals(BaseModel):
    trip_count: int = 0
    party: SideAggregateTotals = Field(default_factory=SideAggregateTotals)
    operator: SideAggregateTotals = Field(default_factory=SideAggregateTotals)
    freight_diff: float = 0.0
    mamul_diff: float = 0.0
    gross_margin: float = 0.0


class BrokerageListResponse(BaseModel):
    items: List[BrokerageTripOut]
    summary: BrokerageSummaryTotals


class SettlementAllocationInput(BaseModel):
    trip_id: str
    allocated_amount: Optional[float] = None


class SettlementBatchCreate(BaseModel):
    """Create a lump-sum batch settlement across 1..N trips."""

    side: SettlementSide
    party_id: Optional[str] = None
    party_name: Optional[str] = None
    settlement_date: date
    total_paid_received: float = Field(..., ge=0)
    trip_ids: List[str] = Field(..., min_length=1)
    allocations: Optional[List[SettlementAllocationInput]] = None
    remarks: Optional[str] = Field(default="Nil", max_length=250)
    notes: Optional[str] = Field(default=None, max_length=300)


class SettlementAllocationOut(BaseModel):
    trip_id: str
    s_no: int
    vehicle_no: str
    expected_amount: float
    allocated_amount: float
    remaining_gap: float


class SettlementBatchOut(BaseModel):
    id: str
    side: SettlementSide
    party_id: Optional[str] = None
    party_name: Optional[str] = None
    settlement_date: date
    total_expected: float
    total_paid_received: float
    gap: float
    trip_allocations: List[SettlementAllocationOut]
    notes: Optional[str] = None
    created_at: Optional[datetime] = None


def _date_iso(val: Optional[date]) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val)[:10]


def _parse_date(val) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def compute_ledger_side(side: LedgerSideInput, batch_id: Optional[str] = None) -> dict:
    """Compute server-authoritative totals for a party or operator ledger side."""
    tranches_mongo = []
    advance_total = 0.0
    latest_date: Optional[str] = _date_iso(side.adv_pay_date)

    for t in side.advance_tranches:
        amt = round(float(t.amount), 2)
        advance_total += amt
        pdate = _date_iso(t.pay_date)
        if pdate and (latest_date is None or pdate > latest_date):
            latest_date = pdate
        tranches_mongo.append(
            {
                "amount": amt,
                "pay_date": pdate,
                "mode": t.mode,
                "pump_tx_id": t.pump_tx_id,
                "reference": t.reference,
                "notes": t.notes,
            }
        )

    fair = round(float(side.fair), 2)
    mamul = round(float(side.mamul), 2)
    advance_total = round(advance_total, 2)
    balance = round(fair - mamul - advance_total, 2)
    hammali_tds = round(float(side.hammali_tds), 2)
    net_amount = round(balance + hammali_tds, 2)
    bal_pay = round(float(side.bal_pay), 2)
    gap = round(net_amount - bal_pay, 2)

    return {
        "fair": fair,
        "mamul": mamul,
        "advance_tranches": tranches_mongo,
        "advance_total": advance_total,
        "adv_pay_date": latest_date,
        "balance": balance,
        "hammali_tds": hammali_tds,
        "net_amount": net_amount,
        "pod_status": side.pod_status,
        "pod_date": _date_iso(side.pod_date),
        "bal_pay": bal_pay,
        "bal_pay_date": _date_iso(side.bal_pay_date),
        "settlement_batch_id": batch_id,
        "gap": gap,
        "remarks": side.remarks.strip() if side.remarks else None,
        "difference_note": side.difference_note.strip()
        if side.difference_note
        else None,
    }


def compute_margin(party_doc: dict, operator_doc: dict) -> dict:
    """Compute Net Brokerage Margin = (Party Fair - Party Mamul) - (Op Fair - Op Mamul)."""
    freight_diff = round(party_doc["fair"] - operator_doc["fair"], 2)
    mamul_diff = round(operator_doc["mamul"] - party_doc["mamul"], 2)
    gross_margin = round(
        (party_doc["fair"] - party_doc["mamul"])
        - (operator_doc["fair"] - operator_doc["mamul"]),
        2,
    )
    return {
        "freight_diff": freight_diff,
        "mamul_diff": mamul_diff,
        "gross_margin": gross_margin,
    }


def _serialize_side(doc: dict) -> LedgerSideOut:
    tranches = [
        AdvanceTranche(
            amount=t["amount"],
            pay_date=_parse_date(t.get("pay_date")),
            mode=t.get("mode", "BANK"),
            pump_tx_id=t.get("pump_tx_id"),
            reference=t.get("reference"),
            notes=t.get("notes"),
        )
        for t in doc.get("advance_tranches", [])
    ]
    return LedgerSideOut(
        fair=doc["fair"],
        mamul=doc["mamul"],
        advance_tranches=tranches,
        advance_total=doc["advance_total"],
        adv_pay_date=_parse_date(doc.get("adv_pay_date")),
        balance=doc["balance"],
        hammali_tds=doc["hammali_tds"],
        net_amount=doc["net_amount"],
        pod_status=doc.get("pod_status", "Pending"),
        pod_date=_parse_date(doc.get("pod_date")),
        bal_pay=doc.get("bal_pay", 0.0),
        bal_pay_date=_parse_date(doc.get("bal_pay_date")),
        settlement_batch_id=str(doc["settlement_batch_id"])
        if doc.get("settlement_batch_id")
        else None,
        gap=doc["gap"],
        remarks=doc.get("remarks"),
        difference_note=doc.get("difference_note"),
    )


def serialize_brokerage_trip(doc: dict) -> BrokerageTripOut:
    return BrokerageTripOut(
        id=str(doc["_id"]),
        s_no=doc["s_no"],
        financial_year=doc["financial_year"],
        trip_date=_parse_date(doc["trip_date"]),
        vehicle_no=doc["vehicle_no"],
        from_location=doc["from_location"],
        to_location=doc["to_location"],
        transporter_id=str(doc["transporter_id"])
        if doc.get("transporter_id")
        else None,
        transporter_name=doc["transporter_name"],
        operator_id=str(doc["operator_id"]) if doc.get("operator_id") else None,
        operator_name=doc["operator_name"],
        party_billing=_serialize_side(doc["party_billing"]),
        operator_payable=_serialize_side(doc["operator_payable"]),
        margin=MarginSummary(**doc["margin"]),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


def serialize_settlement_batch(doc: dict) -> SettlementBatchOut:
    return SettlementBatchOut(
        id=str(doc["_id"]),
        side=doc["side"],
        party_id=str(doc["party_id"]) if doc.get("party_id") else None,
        party_name=doc.get("party_name"),
        settlement_date=_parse_date(doc["settlement_date"]),
        total_expected=doc["total_expected"],
        total_paid_received=doc["total_paid_received"],
        gap=doc["gap"],
        trip_allocations=[
            SettlementAllocationOut(
                trip_id=str(a["trip_id"]),
                s_no=a["s_no"],
                vehicle_no=a["vehicle_no"],
                expected_amount=a["expected_amount"],
                allocated_amount=a["allocated_amount"],
                remaining_gap=a["remaining_gap"],
            )
            for a in doc.get("trip_allocations", [])
        ],
        notes=doc.get("notes"),
        created_at=doc.get("created_at"),
    )
