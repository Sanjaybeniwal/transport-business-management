"""Public website CMS & client quote inquiry endpoints for beniwallogistics.com."""

from datetime import datetime, timedelta, timezone
import re
from typing import List, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.bot_protection import (
    contains_spam_or_injection,
    create_form_token,
    verify_form_token,
)
from app.core.database import get_database
from app.core.deps import require_roles
from app.schemas.website import (
    DEFAULT_WEBSITE_SETTINGS,
    InquiryCreate,
    InquiryOut,
    InquiryStatus,
    InquiryUpdate,
    WebsitePublicOut,
    WebsiteSettingsOut,
    WebsiteSettingsPayload,
    serialize_inquiry,
    serialize_settings,
)

router = APIRouter(prefix="/website", tags=["Public Website CMS"])

PUBLIC_KEY = "public_site"


async def _get_or_seed_settings(db: AsyncIOMotorDatabase) -> dict:
    doc = await db.site_settings.find_one({"key": PUBLIC_KEY})
    if doc:
        return doc
    now = datetime.now(timezone.utc)
    seed = {**DEFAULT_WEBSITE_SETTINGS, "updated_at": now}
    await db.site_settings.update_one(
        {"key": PUBLIC_KEY},
        {"$setOnInsert": seed},
        upsert=True,
    )
    return await db.site_settings.find_one({"key": PUBLIC_KEY}) or seed


@router.get("/public", response_model=WebsitePublicOut)
async def get_public_website_settings(
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> WebsitePublicOut:
    """Publicly serve website details and an anti-bot form token (no auth required)."""
    doc = await _get_or_seed_settings(db)
    return serialize_settings(doc, form_token=create_form_token())


@router.post("/inquiries", response_model=InquiryOut, status_code=status.HTTP_201_CREATED)
async def submit_public_inquiry(
    payload: InquiryCreate,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> InquiryOut:
    """Submit a public freight quote / contact inquiry with anti-bot and spam verification."""
    if payload.company_website and payload.company_website.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Automated spam submission blocked.",
        )

    ok_tok, tok_err = verify_form_token(payload.form_token)
    if not ok_tok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=tok_err)

    if contains_spam_or_injection(
        payload.name,
        payload.company,
        payload.from_location,
        payload.to_location,
        payload.vehicle_type,
        payload.weight_or_load,
        payload.message,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Links, HTML tags, or scripts are not permitted in inquiry fields.",
        )

    phone_digits = re.sub(r"\D", "", payload.phone or "")
    if len(phone_digits) < 7 or len(phone_digits) > 15:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid 7–15 digit contact phone number.",
        )

    now = datetime.now(timezone.utc)
    clean_phone = " ".join(payload.phone.strip().split())
    clean_from = " ".join(payload.from_location.strip().split())
    clean_to = " ".join(payload.to_location.strip().split())

    recent_dup = await db.site_inquiries.find_one(
        {
            "phone": clean_phone,
            "from_location": clean_from,
            "to_location": clean_to,
            "created_at": {"$gte": now - timedelta(minutes=15)},
        }
    )
    if recent_dup:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="A matching quote inquiry for this route was already submitted recently.",
        )

    doc = {
        "name": " ".join(payload.name.strip().split()),
        "company": " ".join(payload.company.strip().split()) if payload.company and payload.company.strip() else None,
        "phone": clean_phone,
        "email": payload.email.strip() if payload.email and payload.email.strip() else None,
        "from_location": clean_from,
        "to_location": clean_to,
        "vehicle_type": payload.vehicle_type.strip() if payload.vehicle_type and payload.vehicle_type.strip() else None,
        "weight_or_load": payload.weight_or_load.strip() if payload.weight_or_load and payload.weight_or_load.strip() else None,
        "message": payload.message.strip() if payload.message and payload.message.strip() else None,
        "status": "NEW",
        "admin_notes": None,
        "created_at": now,
        "updated_at": now,
    }
    res = await db.site_inquiries.insert_one(doc)
    created = await db.site_inquiries.find_one({"_id": res.inserted_id})
    return serialize_inquiry(created)


@router.get("/admin/settings", response_model=WebsiteSettingsOut)
async def get_admin_website_settings(
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> WebsiteSettingsOut:
    """Fetch website CMS configuration for Admin editor."""
    doc = await _get_or_seed_settings(db)
    return serialize_settings(doc)


@router.put("/admin/settings", response_model=WebsiteSettingsOut)
async def update_admin_website_settings(
    payload: WebsiteSettingsPayload,
    current_user: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> WebsiteSettingsOut:
    """Update public website details (Admin only)."""
    now = datetime.now(timezone.utc)
    update_doc = {
        **payload.model_dump(),
        "key": PUBLIC_KEY,
        "updated_by": current_user["_id"],
        "updated_at": now,
    }
    updated = await db.site_settings.find_one_and_update(
        {"key": PUBLIC_KEY},
        {"$set": update_doc},
        upsert=True,
        return_document=True,
    )
    return serialize_settings(updated)


@router.get("/admin/inquiries", response_model=List[InquiryOut])
async def list_admin_inquiries(
    status_filter: Optional[InquiryStatus] = Query(default=None),
    search: Optional[str] = None,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> List[InquiryOut]:
    """List public quote inquiries newest-first with optional search & status filter (Admin only)."""
    query: dict = {}
    if status_filter:
        query["status"] = status_filter
    if search and search.strip():
        term = search.strip()
        query["$or"] = [
            {"name": {"$regex": term, "$options": "i"}},
            {"company": {"$regex": term, "$options": "i"}},
            {"phone": {"$regex": term, "$options": "i"}},
            {"email": {"$regex": term, "$options": "i"}},
            {"from_location": {"$regex": term, "$options": "i"}},
            {"to_location": {"$regex": term, "$options": "i"}},
            {"vehicle_type": {"$regex": term, "$options": "i"}},
            {"message": {"$regex": term, "$options": "i"}},
        ]
    docs = (
        await db.site_inquiries.find(query)
        .sort([("created_at", -1), ("_id", -1)])
        .to_list(length=1000)
    )
    return [serialize_inquiry(d) for d in docs]


@router.patch("/admin/inquiries/{inquiry_id}", response_model=InquiryOut)
async def update_admin_inquiry(
    inquiry_id: str,
    payload: InquiryUpdate,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> InquiryOut:
    """Update inquiry follow-up status or internal admin notes."""
    try:
        oid = ObjectId(inquiry_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid inquiry id")
    updates: dict = {"updated_at": datetime.now(timezone.utc)}
    if payload.status is not None:
        updates["status"] = payload.status
    if payload.admin_notes is not None:
        updates["admin_notes"] = payload.admin_notes.strip() or None
    updated = await db.site_inquiries.find_one_and_update(
        {"_id": oid},
        {"$set": updates},
        return_document=True,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inquiry not found")
    return serialize_inquiry(updated)


@router.delete("/admin/inquiries/{inquiry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_admin_inquiry(
    inquiry_id: str,
    _: dict = Depends(require_roles("admin")),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Delete a website quote inquiry (Admin only)."""
    try:
        oid = ObjectId(inquiry_id)
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid inquiry id")
    res = await db.site_inquiries.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inquiry not found")
