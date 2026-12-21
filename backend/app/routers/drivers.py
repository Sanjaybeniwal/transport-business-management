"""Driver master CRUD endpoints."""

from datetime import date, datetime, timezone
from typing import List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.masters import (
    DriverCreate,
    DriverOut,
    DriverUpdate,
    serialize_driver,
)

router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.get("", response_model=List[DriverOut])
async def list_drivers(
    search: Optional[str] = None,
    active_only: bool = Query(default=False),
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[DriverOut]:
    """List fleet drivers."""
    query: dict = {}
    if active_only:
        query["is_active"] = True
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"name": {"$regex": term, "$options": "i"}},
            {"phone": {"$regex": term, "$options": "i"}},
            {"license_no": {"$regex": term, "$options": "i"}},
        ]
    docs = await db.drivers.find(query).sort("name", 1).to_list(length=500)
    return [serialize_driver(doc) for doc in docs]


@router.post("", response_model=DriverOut, status_code=status.HTTP_201_CREATED)
async def create_driver(
    payload: DriverCreate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> DriverOut:
    """Create a new driver master record."""
    now = datetime.now(timezone.utc)
    doc = {
        "name": payload.name,
        "phone": payload.phone.strip() if payload.phone else None,
        "license_no": payload.license_no.strip().upper() if payload.license_no else None,
        "license_expiry": payload.license_expiry.isoformat()
        if isinstance(payload.license_expiry, date)
        else None,
        "emergency_contact": payload.emergency_contact.strip()
        if payload.emergency_contact
        else None,
        "monthly_salary": payload.monthly_salary,
        "notes": payload.notes.strip() if payload.notes else None,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    res = await db.drivers.insert_one(doc)
    created = await db.drivers.find_one({"_id": res.inserted_id})
    return serialize_driver(created)


@router.patch("/{driver_id}", response_model=DriverOut)
async def update_driver(
    driver_id: str,
    payload: DriverUpdate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> DriverOut:
    """Update a driver and sync denormalized details onto assigned vehicles."""
    try:
        oid = ObjectId(driver_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid driver id")

    updates: dict = {}
    if payload.name is not None:
        updates["name"] = payload.name
    if payload.phone is not None:
        updates["phone"] = payload.phone.strip() or None
    if payload.license_no is not None:
        updates["license_no"] = payload.license_no.strip().upper() or None
    if payload.license_expiry is not None:
        updates["license_expiry"] = payload.license_expiry.isoformat()
    if payload.emergency_contact is not None:
        updates["emergency_contact"] = payload.emergency_contact.strip() or None
    if payload.monthly_salary is not None:
        updates["monthly_salary"] = payload.monthly_salary
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip() or None
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    updated = await db.drivers.find_one_and_update(
        {"_id": oid}, {"$set": updates}, return_document=True
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

    await db.vehicles.update_many(
        {"assigned_driver_id": oid},
        {
            "$set": {
                "assigned_driver_name": updated["name"],
                "assigned_driver_phone": updated.get("phone"),
                "assigned_driver_license_no": updated.get("license_no"),
                "updated_at": updates["updated_at"],
            }
        },
    )
    return serialize_driver(updated)


@router.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_driver(
    driver_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a driver and clear assignments on vehicles."""
    try:
        oid = ObjectId(driver_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid driver id")
    res = await db.drivers.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")
    await db.vehicles.update_many(
        {"assigned_driver_id": oid},
        {
            "$set": {
                "assigned_driver_id": None,
                "assigned_driver_name": None,
                "assigned_driver_phone": None,
                "assigned_driver_license_no": None,
            }
        },
    )
