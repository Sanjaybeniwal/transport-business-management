"""Profile management & Admin effective-dated KM Fair Rate endpoints."""

from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.database import get_database
from app.core.deps import get_current_user, require_roles
from app.core.security import hash_password, verify_password
from app.schemas.auth import UserOut, serialize_user
from app.schemas.profile import (
    EffectiveKmRateOut,
    KmRateRuleCreate,
    KmRateRuleOut,
    ProfileOverviewOut,
    ProfileUpdate,
    serialize_km_rule,
)

router = APIRouter(prefix="/profile", tags=["Profile & KM Rate Settings"])


async def _ensure_baseline_rule(db: AsyncIOMotorDatabase) -> None:
    count = await db.km_rate_rules.count_documents({})
    if count == 0:
        await db.km_rate_rules.insert_one(
            {
                "vehicle_no": "ALL",
                "effective_from": "2025-04-01",
                "km_rate": 18.0,
                "notes": "Initial baseline KM fair rate",
                "updated_by_name": "System Default",
                "created_at": datetime.now(timezone.utc),
            }
        )


async def resolve_effective_km_rate(
    db: AsyncIOMotorDatabase,
    vehicle_no: str,
    as_of_date: date,
    fallback_rate: float = 18.0,
) -> tuple[float, Optional[date], str]:
    """Return (rate, effective_from, scope) applicable on as_of_date without touching past cycles."""
    clean_v = " ".join(vehicle_no.strip().split()).upper().replace(" ", "")
    target_iso = as_of_date.isoformat()
    rules = (
        await db.km_rate_rules.find(
            {
                "vehicle_no": {"$in": [clean_v, "ALL"]},
                "effective_from": {"$lte": target_iso},
            }
        )
        .to_list(length=500)
    )
    if not rules:
        return round(float(fallback_rate), 2), None, "VEHICLE_DEFAULT"

    # Prefer latest effective_from; on tie, prefer vehicle-specific over ALL, then latest created_at
    best = max(
        rules,
        key=lambda r: (
            str(r["effective_from"]),
            1 if r.get("vehicle_no") == clean_v else 0,
            str(r.get("created_at") or ""),
        ),
    )
    return (
        round(float(best["km_rate"]), 2),
        date.fromisoformat(str(best["effective_from"])[:10]),
        best.get("vehicle_no", "ALL"),
    )


@router.get("", response_model=ProfileOverviewOut)
async def get_profile_overview(
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ProfileOverviewOut:
    """Return signed-in user profile and effective-dated KM fair rate history."""
    await _ensure_baseline_rule(db)
    today = date.today()
    today_iso = today.isoformat()

    all_rules = (
        await db.km_rate_rules.find({})
        .sort([("effective_from", -1), ("created_at", -1), ("_id", -1)])
        .to_list(length=200)
    )
    current_rate, _, _ = await resolve_effective_km_rate(db, "ALL", today, 18.0)

    future_rules = [r for r in all_rules if str(r["effective_from"]) > today_iso]
    next_rule = (
        serialize_km_rule(min(future_rules, key=lambda r: str(r["effective_from"])))
        if future_rules
        else None
    )

    return ProfileOverviewOut(
        user=serialize_user(current_user),
        current_global_km_rate=current_rate,
        next_scheduled_rule=next_rule,
        rate_rules=[serialize_km_rule(r) for r in all_rules],
    )


@router.patch("/me", response_model=UserOut)
async def update_my_profile(
    payload: ProfileUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserOut:
    """Update signed-in user's name, email, or password."""
    updates: dict = {}
    if payload.full_name is not None:
        updates["full_name"] = " ".join(payload.full_name.strip().split())
    if payload.email is not None:
        updates["email"] = payload.email.strip().lower() or None

    if payload.new_password is not None:
        if not payload.current_password or not verify_password(
            payload.current_password, current_user.get("password_hash", "")
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )
        updates["password_hash"] = hash_password(payload.new_password)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No profile fields to update"
        )

    updates["updated_at"] = datetime.now(timezone.utc)
    updated = await db.users.find_one_and_update(
        {"_id": current_user["_id"]},
        {"$set": updates},
        return_document=True,
    )
    return serialize_user(updated)


@router.get("/km-rate/effective", response_model=EffectiveKmRateOut)
async def get_effective_km_rate(
    vehicle_no: str = Query(default="ALL"),
    as_of_date: Optional[date] = None,
    _: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> EffectiveKmRateOut:
    """Resolve active KM fair rate on a specific trip/cycle date."""
    await _ensure_baseline_rule(db)
    target_dt = as_of_date or date.today()
    clean_v = " ".join(vehicle_no.strip().split()).upper().replace(" ", "") or "ALL"
    fallback = 18.0
    if clean_v != "ALL":
        vdoc = await db.vehicles.find_one({"vehicle_no": clean_v})
        if vdoc and vdoc.get("km_rate"):
            fallback = float(vdoc["km_rate"])
    rate, ef, scope = await resolve_effective_km_rate(db, clean_v, target_dt, fallback)
    return EffectiveKmRateOut(
        vehicle_no=clean_v,
        as_of_date=target_dt,
        km_rate=rate,
        effective_from=ef,
        rule_scope=scope,
    )


@router.post("/km-rate", response_model=KmRateRuleOut, status_code=status.HTTP_201_CREATED)
async def upsert_km_rate_rule(
    payload: KmRateRuleCreate,
    current_user: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> KmRateRuleOut:
    """Create or update an effective-dated KM fair charge (applies ONLY on/after effective_from; preserves old data)."""
    await _ensure_baseline_rule(db)
    now = datetime.now(timezone.utc)
    ef_iso = payload.effective_from.isoformat()
    rate = round(float(payload.km_rate), 2)

    if payload.vehicle_no != "ALL":
        veh = await db.vehicles.find_one({"vehicle_no": payload.vehicle_no})
        if not veh:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Vehicle '{payload.vehicle_no}' not found",
            )

    doc = await db.km_rate_rules.find_one_and_update(
        {"vehicle_no": payload.vehicle_no, "effective_from": ef_iso},
        {
            "$set": {
                "km_rate": rate,
                "notes": payload.notes.strip() if payload.notes and payload.notes.strip() else None,
                "updated_by": current_user["_id"],
                "updated_by_name": current_user.get("full_name") or current_user["username"],
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
        return_document=True,
    )

    # Refresh vehicle's current display km_rate ONLY if the rule is already active today
    if payload.effective_from <= date.today():
        if payload.vehicle_no == "ALL":
            await db.vehicles.update_many(
                {"ownership_type": "OWNED_COMMERCIAL"},
                {"$set": {"km_rate": rate, "updated_at": now}},
            )
        else:
            await db.vehicles.update_one(
                {"vehicle_no": payload.vehicle_no},
                {"$set": {"km_rate": rate, "updated_at": now}},
            )

    return serialize_km_rule(doc)
