"""Routes master endpoints."""

from datetime import datetime, timezone
from typing import List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.schemas.masters import RouteCreate, RouteOut, RouteUpdate, serialize_route

router = APIRouter(prefix="/routes", tags=["Routes"])


@router.get("", response_model=List[RouteOut])
async def list_routes(
    search: Optional[str] = None,
    active_only: bool = False,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[RouteOut]:
    """List standardized origin-destination routes."""
    query: dict = {}
    if active_only:
        query["is_active"] = True
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"origin": {"$regex": term, "$options": "i"}},
            {"destination": {"$regex": term, "$options": "i"}},
        ]

    docs = (
        await db.routes.find(query)
        .sort([("origin", 1), ("destination", 1)])
        .to_list(length=500)
    )
    return [serialize_route(doc) for doc in docs]


@router.post("", response_model=RouteOut, status_code=status.HTTP_201_CREATED)
async def create_route(
    payload: RouteCreate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> RouteOut:
    """Create a standardized route."""
    now = datetime.now(timezone.utc)
    doc = {
        "origin": payload.origin,
        "destination": payload.destination,
        "origin_aliases": [a.strip() for a in payload.origin_aliases if a.strip()],
        "destination_aliases": [
            a.strip() for a in payload.destination_aliases if a.strip()
        ],
        "reference_party_fair": payload.reference_party_fair,
        "reference_operator_fair": payload.reference_operator_fair,
        "default_hammali": payload.default_hammali,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.routes.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Route '{payload.origin} -> {payload.destination}' already exists",
        )
    created = await db.routes.find_one({"_id": res.inserted_id})
    return serialize_route(created)


@router.patch("/{route_id}", response_model=RouteOut)
async def update_route(
    route_id: str,
    payload: RouteUpdate,
    _: dict = Depends(require_roles("admin", "operations", "accounts")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> RouteOut:
    """Update a route."""
    try:
        oid = ObjectId(route_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid route id")

    updates: dict = {}
    if payload.origin is not None:
        updates["origin"] = payload.origin.strip()
    if payload.destination is not None:
        updates["destination"] = payload.destination.strip()
    if payload.origin_aliases is not None:
        updates["origin_aliases"] = [a.strip() for a in payload.origin_aliases if a.strip()]
    if payload.destination_aliases is not None:
        updates["destination_aliases"] = [
            a.strip() for a in payload.destination_aliases if a.strip()
        ]
    if payload.reference_party_fair is not None:
        updates["reference_party_fair"] = payload.reference_party_fair
    if payload.reference_operator_fair is not None:
        updates["reference_operator_fair"] = payload.reference_operator_fair
    if payload.default_hammali is not None:
        updates["default_hammali"] = payload.default_hammali
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    try:
        updated = await db.routes.find_one_and_update(
            {"_id": oid},
            {"$set": updates},
            return_document=True,
        )
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A route with that origin and destination already exists",
        )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
    return serialize_route(updated)


@router.delete("/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_route(
    route_id: str,
    _: dict = Depends(require_roles("admin", "operations")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a route."""
    try:
        oid = ObjectId(route_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid route id")
    res = await db.routes.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")
