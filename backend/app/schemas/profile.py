"""Schemas for User Profile & Effective-Dated KM Fair Rate management."""

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from app.schemas.auth import UserOut


class ProfileUpdate(BaseModel):
    """Update signed-in user's profile details or password."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=120)
    current_password: Optional[str] = Field(default=None, min_length=4, max_length=128)
    new_password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class KmRateRuleCreate(BaseModel):
    """Set a new KM fair rate starting from an effective date (never mutates historical records)."""

    km_rate: float = Field(..., gt=0, le=1000)
    effective_from: date
    vehicle_no: str = Field(default="ALL", min_length=3, max_length=24)
    notes: Optional[str] = Field(default=None, max_length=200)

    @field_validator("vehicle_no")
    @classmethod
    def norm_veh(cls, v: str) -> str:
        clean = " ".join(v.strip().split()).upper().replace(" ", "")
        return clean or "ALL"


class KmRateRuleOut(BaseModel):
    id: str
    km_rate: float
    effective_from: date
    vehicle_no: str
    notes: Optional[str] = None
    updated_by_name: Optional[str] = None
    created_at: Optional[datetime] = None


class EffectiveKmRateOut(BaseModel):
    vehicle_no: str
    as_of_date: date
    km_rate: float
    effective_from: Optional[date] = None
    rule_scope: str = "DEFAULT"


class ProfileOverviewOut(BaseModel):
    user: UserOut
    current_global_km_rate: float
    next_scheduled_rule: Optional[KmRateRuleOut] = None
    rate_rules: List[KmRateRuleOut] = Field(default_factory=list)


def serialize_km_rule(doc: dict) -> KmRateRuleOut:
    ef = doc["effective_from"]
    ef_date = ef if isinstance(ef, date) else date.fromisoformat(str(ef)[:10])
    return KmRateRuleOut(
        id=str(doc["_id"]),
        km_rate=round(float(doc["km_rate"]), 2),
        effective_from=ef_date,
        vehicle_no=doc.get("vehicle_no", "ALL"),
        notes=doc.get("notes"),
        updated_by_name=doc.get("updated_by_name"),
        created_at=doc.get("created_at"),
    )
