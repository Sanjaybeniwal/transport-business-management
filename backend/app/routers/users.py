"""Admin-only user management endpoints."""

from datetime import datetime, timezone
from typing import List
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError
from app.core.database import get_database
from app.core.deps import require_roles
from app.core.security import hash_password
from app.schemas.auth import UserCreate, UserOut, UserUpdate, serialize_user

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=List[UserOut])
async def list_users(
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[UserOut]:
    """List all users (admin only)."""
    cursor = db.users.find({}).sort("created_at", 1)
    docs = await cursor.to_list(length=200)
    return [serialize_user(doc) for doc in docs]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserOut:
    """Create a new user account (admin only)."""
    now = datetime.now(timezone.utc)
    doc = {
        "username": payload.username.strip().lower(),
        "full_name": payload.full_name.strip(),
        "email": payload.email.strip().lower() if payload.email else None,
        "password_hash": hash_password(payload.password),
        "role": payload.role,
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = await db.users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )
    created = await db.users.find_one({"_id": res.inserted_id})
    return serialize_user(created)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserOut:
    """Update user role, activation status, profile, or password (admin only)."""
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user id")

    updates = {}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name.strip()
    if payload.email is not None:
        updates["email"] = payload.email.strip().lower() or None
    if payload.role is not None:
        updates["role"] = payload.role
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    if payload.password is not None:
        updates["password_hash"] = hash_password(payload.password)

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    updates["updated_at"] = datetime.now(timezone.utc)
    updated = await db.users.find_one_and_update(
        {"_id": oid},
        {"$set": updates},
        return_document=True,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return serialize_user(updated)
