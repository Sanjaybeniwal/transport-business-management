"""Schemas for Vehicles, Parties, Routes, and Compliance Alerts."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

OwnershipType = Literal["OWNED_COMMERCIAL", "OWNED_SUPPORT", "MARKET"]
PartyType = Literal["TRANSPORTER", "OPERATOR", "BOTH"]


def _clean_upper(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.strip().split()).upper()
    return cleaned or None


def _clean_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.strip().split())
    return cleaned or None


class ComplianceInfo(BaseModel):
    """Vehicle statutory document expiry dates."""

    insurance_expiry: Optional[date] = None
    fitness_expiry: Optional[date] = None
    pucc_expiry: Optional[date] = None
    national_permit_expiry: Optional[date] = None
    permit_expiry: Optional[date] = None
    tax_expiry: Optional[date] = None


class ServiceInfo(BaseModel):
    """Vehicle maintenance tracking."""

    last_service_km: Optional[int] = Field(default=None, ge=0)
    last_service_date: Optional[date] = None


class VehicleCreate(BaseModel):
    """Create vehicle payload."""

    vehicle_no: str = Field(..., min_length=4, max_length=24)
    ownership_type: OwnershipType = "MARKET"
    chassis_no: Optional[str] = Field(default=None, max_length=64)
    engine_no: Optional[str] = Field(default=None, max_length=64)
    default_operator_id: Optional[str] = None
    assigned_driver_id: Optional[str] = None
    monthly_emi: Optional[float] = Field(default=None, ge=0)
    km_rate: Optional[float] = Field(default=18.0, ge=0)
    compliance: ComplianceInfo = Field(default_factory=ComplianceInfo)
    service: ServiceInfo = Field(default_factory=ServiceInfo)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("vehicle_no")
    @classmethod
    def normalize_vehicle_no(cls, v: str) -> str:
        cleaned = _clean_upper(v)
        if not cleaned or len(cleaned) < 4:
            raise ValueError("Invalid vehicle registration number")
        return cleaned.replace(" ", "")


class VehicleUpdate(BaseModel):
    """Update vehicle payload."""

    vehicle_no: Optional[str] = Field(default=None, min_length=4, max_length=24)
    ownership_type: Optional[OwnershipType] = None
    chassis_no: Optional[str] = Field(default=None, max_length=64)
    engine_no: Optional[str] = Field(default=None, max_length=64)
    default_operator_id: Optional[str] = None
    assigned_driver_id: Optional[str] = None
    monthly_emi: Optional[float] = Field(default=None, ge=0)
    km_rate: Optional[float] = Field(default=None, ge=0)
    compliance: Optional[ComplianceInfo] = None
    service: Optional[ServiceInfo] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None

    @field_validator("vehicle_no")
    @classmethod
    def normalize_vehicle_no(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_upper(v)
        if not cleaned or len(cleaned) < 4:
            raise ValueError("Invalid vehicle registration number")
        return cleaned.replace(" ", "")


class VehicleOut(BaseModel):
    """Serialized vehicle response."""

    id: str
    vehicle_no: str
    ownership_type: OwnershipType
    chassis_no: Optional[str] = None
    engine_no: Optional[str] = None
    default_operator_id: Optional[str] = None
    default_operator_name: Optional[str] = None
    assigned_driver_id: Optional[str] = None
    assigned_driver_name: Optional[str] = None
    assigned_driver_phone: Optional[str] = None
    assigned_driver_license_no: Optional[str] = None
    monthly_emi: Optional[float] = None
    km_rate: Optional[float] = None
    compliance: ComplianceInfo
    service: ServiceInfo
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ComplianceAlertItem(BaseModel):
    """Expiring or expired compliance document alert."""

    vehicle_id: str
    vehicle_no: str
    ownership_type: OwnershipType
    document_type: str
    document_label: str
    expiry_date: date
    days_remaining: int
    severity: Literal["EXPIRED", "EXPIRING_SOON"]


class PartyCreate(BaseModel):
    """Create Transporter or Operator party."""

    name: str = Field(..., min_length=2, max_length=120)
    party_type: PartyType = "TRANSPORTER"
    city: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=32)
    default_mamul: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        cleaned = _clean_str(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Party name must be at least 2 characters")
        return cleaned


class PartyUpdate(BaseModel):
    """Update Transporter or Operator party."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    party_type: Optional[PartyType] = None
    city: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=32)
    default_mamul: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_str(v) if v is not None else None


class PartyOut(BaseModel):
    """Serialized party response."""

    id: str
    name: str
    party_type: PartyType
    city: Optional[str] = None
    phone: Optional[str] = None
    default_mamul: Optional[float] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class RouteCreate(BaseModel):
    """Create standardized route."""

    origin: str = Field(..., min_length=2, max_length=80)
    destination: str = Field(..., min_length=2, max_length=80)
    origin_aliases: List[str] = Field(default_factory=list)
    destination_aliases: List[str] = Field(default_factory=list)
    reference_party_fair: Optional[float] = Field(default=None, ge=0)
    reference_operator_fair: Optional[float] = Field(default=None, ge=0)
    default_hammali: Optional[float] = Field(default=None, ge=0)

    @field_validator("origin", "destination")
    @classmethod
    def clean_place(cls, v: str) -> str:
        cleaned = _clean_str(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Location name must be at least 2 characters")
        return cleaned


class RouteUpdate(BaseModel):
    """Update route payload."""

    origin: Optional[str] = Field(default=None, min_length=2, max_length=80)
    destination: Optional[str] = Field(default=None, min_length=2, max_length=80)
    origin_aliases: Optional[List[str]] = None
    destination_aliases: Optional[List[str]] = None
    reference_party_fair: Optional[float] = Field(default=None, ge=0)
    reference_operator_fair: Optional[float] = Field(default=None, ge=0)
    default_hammali: Optional[float] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class RouteOut(BaseModel):
    """Serialized route response."""

    id: str
    origin: str
    destination: str
    origin_aliases: List[str] = Field(default_factory=list)
    destination_aliases: List[str] = Field(default_factory=list)
    reference_party_fair: Optional[float] = None
    reference_operator_fair: Optional[float] = None
    default_hammali: Optional[float] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


def _to_date(val) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        return date.fromisoformat(val[:10])
    return None


def compliance_to_mongo(info: ComplianceInfo) -> dict:
    """Convert date fields to ISO strings for clean MongoDB storage."""
    return {
        k: v.isoformat() if isinstance(v, date) else None
        for k, v in info.model_dump().items()
    }


def service_to_mongo(info: ServiceInfo) -> dict:
    """Convert ServiceInfo to MongoDB dict."""
    return {
        "last_service_km": info.last_service_km,
        "last_service_date": info.last_service_date.isoformat()
        if isinstance(info.last_service_date, date)
        else None,
    }


def serialize_vehicle(doc: dict) -> VehicleOut:
    """Map MongoDB vehicle document to VehicleOut."""
    comp = doc.get("compliance") or {}
    srv = doc.get("service") or {}
    return VehicleOut(
        id=str(doc["_id"]),
        vehicle_no=doc["vehicle_no"],
        ownership_type=doc.get("ownership_type", "MARKET"),
        chassis_no=doc.get("chassis_no"),
        engine_no=doc.get("engine_no"),
        default_operator_id=str(doc["default_operator_id"])
        if doc.get("default_operator_id")
        else None,
        default_operator_name=doc.get("default_operator_name"),
        assigned_driver_id=str(doc["assigned_driver_id"])
        if doc.get("assigned_driver_id")
        else None,
        assigned_driver_name=doc.get("assigned_driver_name"),
        assigned_driver_phone=doc.get("assigned_driver_phone"),
        assigned_driver_license_no=doc.get("assigned_driver_license_no"),
        monthly_emi=doc.get("monthly_emi"),
        km_rate=doc.get("km_rate"),
        compliance=ComplianceInfo(
            insurance_expiry=_to_date(comp.get("insurance_expiry")),
            fitness_expiry=_to_date(comp.get("fitness_expiry")),
            pucc_expiry=_to_date(comp.get("pucc_expiry")),
            national_permit_expiry=_to_date(comp.get("national_permit_expiry")),
            permit_expiry=_to_date(comp.get("permit_expiry")),
            tax_expiry=_to_date(comp.get("tax_expiry")),
        ),
        service=ServiceInfo(
            last_service_km=srv.get("last_service_km"),
            last_service_date=_to_date(srv.get("last_service_date")),
        ),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


class DriverCreate(BaseModel):
    """Create driver master record."""

    name: str = Field(..., min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: str) -> str:
        cleaned = _clean_str(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Driver name must be at least 2 characters")
        return cleaned


class DriverUpdate(BaseModel):
    """Update driver record."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_str(v) if v is not None else None


class DriverOut(BaseModel):
    """Serialized driver response."""

    id: str
    name: str
    phone: Optional[str] = None
    license_no: Optional[str] = None
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = None
    monthly_salary: Optional[float] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


def serialize_driver(doc: dict) -> DriverOut:
    """Map MongoDB driver document to DriverOut."""
    return DriverOut(
        id=str(doc["_id"]),
        name=doc["name"],
        phone=doc.get("phone"),
        license_no=doc.get("license_no"),
        license_expiry=_to_date(doc.get("license_expiry")),
        emergency_contact=doc.get("emergency_contact"),
        monthly_salary=doc.get("monthly_salary"),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


def serialize_party(doc: dict) -> PartyOut:
    """Map MongoDB party document to PartyOut."""
    return PartyOut(
        id=str(doc["_id"]),
        name=doc["name"],
        party_type=doc.get("party_type", "TRANSPORTER"),
        city=doc.get("city"),
        phone=doc.get("phone"),
        default_mamul=doc.get("default_mamul"),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


class DriverCreate(BaseModel):
    """Create driver master record."""

    name: str = Field(..., min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: str) -> str:
        cleaned = _clean_str(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Driver name must be at least 2 characters")
        return cleaned


class DriverUpdate(BaseModel):
    """Update driver record."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_str(v) if v is not None else None


class DriverOut(BaseModel):
    """Serialized driver response."""

    id: str
    name: str
    phone: Optional[str] = None
    license_no: Optional[str] = None
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = None
    monthly_salary: Optional[float] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


def serialize_driver(doc: dict) -> DriverOut:
    """Map MongoDB driver document to DriverOut."""
    return DriverOut(
        id=str(doc["_id"]),
        name=doc["name"],
        phone=doc.get("phone"),
        license_no=doc.get("license_no"),
        license_expiry=_to_date(doc.get("license_expiry")),
        emergency_contact=doc.get("emergency_contact"),
        monthly_salary=doc.get("monthly_salary"),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


def serialize_route(doc: dict) -> RouteOut:
    """Map MongoDB route document to RouteOut."""
    return RouteOut(
        id=str(doc["_id"]),
        origin=doc["origin"],
        destination=doc["destination"],
        origin_aliases=doc.get("origin_aliases", []),
        destination_aliases=doc.get("destination_aliases", []),
        reference_party_fair=doc.get("reference_party_fair"),
        reference_operator_fair=doc.get("reference_operator_fair"),
        default_hammali=doc.get("default_hammali"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )


class DriverCreate(BaseModel):
    """Create driver master record."""

    name: str = Field(..., min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: str) -> str:
        cleaned = _clean_str(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Driver name must be at least 2 characters")
        return cleaned


class DriverUpdate(BaseModel):
    """Update driver record."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=32)
    license_no: Optional[str] = Field(default=None, max_length=48)
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = Field(default=None, max_length=64)
    monthly_salary: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=400)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def clean_driver_name(cls, v: Optional[str]) -> Optional[str]:
        return _clean_str(v) if v is not None else None


class DriverOut(BaseModel):
    """Serialized driver response."""

    id: str
    name: str
    phone: Optional[str] = None
    license_no: Optional[str] = None
    license_expiry: Optional[date] = None
    emergency_contact: Optional[str] = None
    monthly_salary: Optional[float] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


def serialize_driver(doc: dict) -> DriverOut:
    """Map MongoDB driver document to DriverOut."""
    return DriverOut(
        id=str(doc["_id"]),
        name=doc["name"],
        phone=doc.get("phone"),
        license_no=doc.get("license_no"),
        license_expiry=_to_date(doc.get("license_expiry")),
        emergency_contact=doc.get("emergency_contact"),
        monthly_salary=doc.get("monthly_salary"),
        notes=doc.get("notes"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )
