"""Vehicles master and compliance alert endpoints."""

from datetime import date, datetime, timezone
from typing import List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.masters import (
    ComplianceAlertItem,
    OwnershipType,
    VehicleCreate,
    VehicleOut,
    VehicleUpdate,
    compliance_to_mongo,
    serialize_vehicle,
    service_to_mongo,
)

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])

COMPLIANCE_FIELDS = [
    ("insurance_expiry", "Insurance"),
    ("fitness_expiry", "Fitness"),
    ("pucc_expiry", "PUCC"),
    ("national_permit_expiry", "National Permit (N.P.)"),
    ("permit_expiry", "Permit"),
    ("tax_expiry", "Road Tax"),
]


async def _resolve_operator(
    db: AsyncIOMotorDatabase, operator_id: Optional[str]
) -> tuple[Optional[ObjectId], Optional[str]]:
    if not operator_id:
        return None, None
    try:
        oid = ObjectId(operator_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid default_operator_id",
        )
    party = await db.parties.find_one({"_id": oid})
    if not party:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced operator party not found",
        )
    return oid, party["name"]


async def _resolve_driver(
    db: AsyncIOMotorDatabase, driver_id: Optional[str]
) -> tuple[Optional[ObjectId], Optional[str], Optional[str], Optional[str]]:
    if not driver_id:
        return None, None, None, None
    try:
        oid = ObjectId(driver_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid assigned_driver_id",
        )
    drv = await db.drivers.find_one({"_id": oid})
    if not drv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced driver not found",
        )
    return oid, drv["name"], drv.get("phone"), drv.get("license_no")


@router.get("/compliance-alerts", response_model=List[ComplianceAlertItem])
async def get_compliance_alerts(
    days: int = Query(default=30, ge=0, le=365),
    include_expired: bool = Query(default=True),
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[ComplianceAlertItem]:
    """Return expired and soon-to-expire compliance documents for active vehicles."""
    today = date.today()
    docs = await db.vehicles.find({"is_active": True}).to_list(length=500)
    alerts: List[ComplianceAlertItem] = []

    for doc in docs:
        comp = doc.get("compliance") or {}
        for field_key, label in COMPLIANCE_FIELDS:
            raw = comp.get(field_key)
            if not raw:
                continue
            exp_date = raw.date() if isinstance(raw, datetime) else date.fromisoformat(str(raw)[:10])
            delta = (exp_date - today).days
            if delta < 0 and include_expired:
                alerts.append(
                    ComplianceAlertItem(
                        vehicle_id=str(doc["_id"]),
                        vehicle_no=doc["vehicle_no"],
                        ownership_type=doc.get("ownership_type", "MARKET"),
                        document_type=field_key,
                        document_label=label,
                        expiry_date=exp_date,
                        days_remaining=delta,
                        severity="EXPIRED",
                    )
                )
            elif 0 <= delta <= days:
                alerts.append(
                    ComplianceAlertItem(
                        vehicle_id=str(doc["_id"]),
                        vehicle_no=doc["vehicle_no"],
                        ownership_type=doc.get("ownership_type", "MARKET"),
                        document_type=field_key,
                        document_label=label,
                        expiry_date=exp_date,
                        days_remaining=delta,
                        severity="EXPIRING_SOON",
                    )
                )

    alerts.sort(key=lambda a: (a.days_remaining, a.vehicle_no, a.document_type))
    return alerts


@router.get("", response_model=List[VehicleOut])
async def list_vehicles(
    ownership_type: Optional[OwnershipType] = None,
    search: Optional[str] = None,
    active_only: bool = False,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[VehicleOut]:
    """List vehicles with optional ownership, status, and search filters."""
    query: dict = {}
    if ownership_type:
        query["ownership_type"] = ownership_type
    if active_only:
        query["is_active"] = True
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"vehicle_no": {"$regex": term, "$options": "i"}},
            {"chassis_no": {"$regex": term, "$options": "i"}},
            {"engine_no": {"$regex": term, "$options": "i"}},
            {"assigned_driver_name": {"$regex": term, "$options": "i"}},
            {"default_operator_name": {"$regex": term, "$options": "i"}},
        ]

    docs = await db.vehicles.find(query).sort("vehicle_no", 1).to_list(length=500)
    return [serialize_vehicle(doc) for doc in docs]


@router.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED)
async def create_vehicle(
    payload: VehicleCreate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehicleOut:
    """Register a new owned or market vehicle."""
    op_id, op_name = await _resolve_operator(db, payload.default_operator_id)
    drv_id, drv_name, drv_phone, drv_lic = await _resolve_driver(
        db, payload.assigned_driver_id
    )
    now = datetime.now(timezone.utc)
    doc = {
        "vehicle_no": payload.vehicle_no,
        "ownership_type": payload.ownership_type,
        "chassis_no": payload.chassis_no.strip() if payload.chassis_no else None,
        "engine_no": payload.engine_no.strip() if payload.engine_no else None,
        "default_operator_id": op_id,
        "default_operator_name": op_name,
        "assigned_driver_id": drv_id,
        "assigned_driver_name": drv_name,
        "assigned_driver_phone": drv_phone,
        "assigned_driver_license_no": drv_lic,
        "monthly_emi": payload.monthly_emi,
        "km_rate": payload.km_rate,
        "compliance": compliance_to_mongo(payload.compliance),
        "service": service_to_mongo(payload.service),
        "notes": payload.notes.strip() if payload.notes else None,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.vehicles.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicle '{payload.vehicle_no}' already exists",
        )
    created = await db.vehicles.find_one({"_id": res.inserted_id})
    return serialize_vehicle(created)


@router.get("/{vehicle_id}", response_model=VehicleOut)
async def get_vehicle(
    vehicle_id: str,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehicleOut:
    """Fetch a single vehicle by ID."""
    try:
        oid = ObjectId(vehicle_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid vehicle id")
    doc = await db.vehicles.find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
    return serialize_vehicle(doc)


@router.patch("/{vehicle_id}", response_model=VehicleOut)
async def update_vehicle(
    vehicle_id: str,
    payload: VehicleUpdate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> VehicleOut:
    """Update vehicle metadata, EMI, KM rate, compliance, or active status."""
    try:
        oid = ObjectId(vehicle_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid vehicle id")

    updates: dict = {}
    if payload.vehicle_no is not None:
        updates["vehicle_no"] = payload.vehicle_no
    if payload.ownership_type is not None:
        updates["ownership_type"] = payload.ownership_type
    if payload.chassis_no is not None:
        updates["chassis_no"] = payload.chassis_no.strip() or None
    if payload.engine_no is not None:
        updates["engine_no"] = payload.engine_no.strip() or None
    if payload.default_operator_id is not None:
        op_id, op_name = await _resolve_operator(db, payload.default_operator_id or None)
        updates["default_operator_id"] = op_id
        updates["default_operator_name"] = op_name
    if payload.assigned_driver_id is not None:
        drv_id, drv_name, drv_phone, drv_lic = await _resolve_driver(
            db, payload.assigned_driver_id or None
        )
        updates["assigned_driver_id"] = drv_id
        updates["assigned_driver_name"] = drv_name
        updates["assigned_driver_phone"] = drv_phone
        updates["assigned_driver_license_no"] = drv_lic
    if payload.monthly_emi is not None:
        updates["monthly_emi"] = payload.monthly_emi
    if payload.km_rate is not None:
        updates["km_rate"] = payload.km_rate
    if payload.compliance is not None:
        updates["compliance"] = compliance_to_mongo(payload.compliance)
    if payload.service is not None:
        updates["service"] = service_to_mongo(payload.service)
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip() or None
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    try:
        updated = await db.vehicles.find_one_and_update(
            {"_id": oid},
            {"$set": updates},
            return_document=True,
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicle '{payload.vehicle_no}' already exists",
        )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
    return serialize_vehicle(updated)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vehicle(
    vehicle_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete an unreferenced vehicle or mark inactive."""
    try:
        oid = ObjectId(vehicle_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid vehicle id")
    res = await db.vehicles.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
