"""Parties master endpoints (Transporters & Fleet Operators)."""

from datetime import datetime, timezone
from typing import List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.masters import (
    PartyCreate,
    PartyOut,
    PartyType,
    PartyUpdate,
    serialize_party,
)

router = APIRouter(prefix="/parties", tags=["Parties"])


@router.get("", response_model=List[PartyOut])
async def list_parties(
    party_type: Optional[PartyType] = None,
    search: Optional[str] = None,
    active_only: bool = False,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[PartyOut]:
    """List Transporters and Operators."""
    query: dict = {}
    if party_type:
        if party_type in ("TRANSPORTER", "OPERATOR"):
            query["party_type"] = {"$in": [party_type, "BOTH"]}
        else:
            query["party_type"] = party_type
    if active_only:
        query["is_active"] = True
    if search and search.strip():
        query["name"] = {"$regex": search.strip(), "$options": "i"}

    docs = await db.parties.find(query).sort("name", 1).to_list(length=500)
    return [serialize_party(doc) for doc in docs]


@router.post("", response_model=PartyOut, status_code=status.HTTP_201_CREATED)
async def create_party(
    payload: PartyCreate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PartyOut:
    """Create a Transporter or Operator."""
    now = datetime.now(timezone.utc)
    doc = {
        "name": payload.name,
        "party_type": payload.party_type,
        "city": payload.city.strip() if payload.city else None,
        "phone": payload.phone.strip() if payload.phone else None,
        "default_mamul": payload.default_mamul,
        "notes": payload.notes.strip() if payload.notes else None,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.parties.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Party '{payload.name}' already exists",
        )
    created = await db.parties.find_one({"_id": res.inserted_id})
    return serialize_party(created)


@router.patch("/{party_id}", response_model=PartyOut)
async def update_party(
    party_id: str,
    payload: PartyUpdate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PartyOut:
    """Update a Transporter or Operator."""
    try:
        oid = ObjectId(party_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid party id")

    updates: dict = {}
    if payload.name is not None:
        updates["name"] = payload.name
    if payload.party_type is not None:
        updates["party_type"] = payload.party_type
    if payload.city is not None:
        updates["city"] = payload.city.strip() or None
    if payload.phone is not None:
        updates["phone"] = payload.phone.strip() or None
    if payload.default_mamul is not None:
        updates["default_mamul"] = payload.default_mamul
    if payload.notes is not None:
        updates["notes"] = payload.notes.strip() or None
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    try:
        updated = await db.parties.find_one_and_update(
            {"_id": oid},
            {"$set": updates},
            return_document=True,
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Party '{payload.name}' already exists",
        )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
    return serialize_party(updated)


@router.delete("/{party_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_party(
    party_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a party."""
    try:
        oid = ObjectId(party_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid party id")
    res = await db.parties.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Party not found")
