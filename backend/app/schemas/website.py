"""Schemas for the public Beniwal Logistics website (CMS settings & client inquiries)."""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

InquiryStatus = Literal["NEW", "CONTACTED", "QUOTED", "CLOSED"]


class StatItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    value: str = Field(..., min_length=1, max_length=40)


class ServiceItem(BaseModel):
    title: str = Field(..., min_length=2, max_length=80)
    description: str = Field(..., min_length=4, max_length=280)
    icon: str = Field(default="truck", max_length=24)


class FleetItem(BaseModel):
    title: str = Field(..., min_length=2, max_length=80)
    capacity: str = Field(..., min_length=1, max_length=60)
    route_focus: str = Field(..., min_length=2, max_length=100)
    highlights: str = Field(..., min_length=2, max_length=240)


class CorridorItem(BaseModel):
    origin: str = Field(..., min_length=2, max_length=60)
    destination: str = Field(..., min_length=2, max_length=60)
    transit_note: str = Field(default="Scheduled FTL & Express Dispatch", max_length=100)


class WebsiteSettingsPayload(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=100)
    short_name: str = Field(default="Beniwal Logistics", min_length=1, max_length=24)
    domain: str = Field(..., min_length=3, max_length=100)
    tagline: str = Field(..., min_length=4, max_length=180)
    hero_badge: str = Field(default="", max_length=100)
    hero_title: str = Field(..., min_length=5, max_length=180)
    hero_subtitle: str = Field(..., min_length=10, max_length=400)
    primary_cta_label: str = Field(default="Request a Freight Quote", min_length=2, max_length=50)
    secondary_cta_label: str = Field(default="Call Dispatch", min_length=2, max_length=50)
    about_title: str = Field(..., min_length=4, max_length=160)
    about_description: str = Field(..., min_length=10, max_length=600)
    phone: str = Field(..., min_length=6, max_length=40)
    whatsapp: str = Field(default="", max_length=40)
    email: str = Field(..., min_length=4, max_length=100)
    head_office: str = Field(..., min_length=4, max_length=220)
    branch_office: str = Field(default="", max_length=220)
    working_hours: str = Field(default="", max_length=120)
    gst_note: str = Field(default="", max_length=140)
    footer_note: str = Field(default="", max_length=180)
    show_stats: bool = True
    show_services: bool = True
    show_fleet: bool = True
    show_corridors: bool = True
    show_about: bool = True
    show_contact_form: bool = True
    stats: List[StatItem] = Field(default_factory=list)
    services: List[ServiceItem] = Field(default_factory=list)
    fleet: List[FleetItem] = Field(default_factory=list)
    corridors: List[CorridorItem] = Field(default_factory=list)


class WebsiteSettingsOut(WebsiteSettingsPayload):
    updated_at: Optional[datetime] = None


class WebsitePublicOut(WebsiteSettingsOut):
    form_token: str = ""


class InquiryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    company: Optional[str] = Field(default=None, max_length=120)
    phone: str = Field(..., min_length=6, max_length=30)
    email: Optional[str] = Field(default=None, max_length=100)
    from_location: str = Field(..., min_length=2, max_length=100)
    to_location: str = Field(..., min_length=2, max_length=100)
    vehicle_type: Optional[str] = Field(default=None, max_length=80)
    weight_or_load: Optional[str] = Field(default=None, max_length=80)
    message: Optional[str] = Field(default=None, max_length=600)
    company_website: Optional[str] = Field(default=None, max_length=200)
    form_token: Optional[str] = Field(default=None, max_length=120)


class InquiryUpdate(BaseModel):
    status: Optional[InquiryStatus] = None
    admin_notes: Optional[str] = Field(default=None, max_length=400)


class InquiryOut(InquiryCreate):
    id: str
    status: InquiryStatus = "NEW"
    admin_notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


DEFAULT_WEBSITE_SETTINGS: dict = {
    "key": "public_site",
    "company_name": "Beniwal Logistics",
    "short_name": "Beniwal Logistics",
    "domain": "beniwallogistics.com",
    "tagline": "Pan-India Full Truckload, Port Container & Dedicated Fleet Solutions",
    "hero_badge": "beniwallogistics.com • Western Ports ↔ North India",
    "hero_title": "Dependable Heavy Freight Across India’s Busiest Industrial Corridors",
    "hero_subtitle": (
        "Beniwal Logistics operates dedicated owned commercial trailers and a trusted "
        "attached fleet across Mumbai, JNPT, Bhiwandi, Vapi, Delhi NCR, Haridwar, "
        "Punjab, and Himachal Pradesh with transparent POD tracking."
    ),
    "primary_cta_label": "Request Freight Quote",
    "secondary_cta_label": "Call Dispatch",
    "about_title": "Direct Accountability from Loading Point to Unloading POD",
    "about_description": (
        "Operating as Beniwal Logistics, our dispatch desks in "
        "Bhiwandi/Mumbai and Delhi NCR coordinate daily commercial placements for factories, "
        "freight forwarders, and distributors. Real-time route monitoring, GPS-equipped "
        "owned vehicles, and clean documentation keep your supply chain moving on schedule."
    ),
    "phone": "+91 98200 00000",
    "whatsapp": "+91 98200 00000",
    "email": "dispatch@beniwallogistics.com",
    "head_office": "Bhiwandi & Navi Mumbai / JNPT Logistics Corridor, Maharashtra",
    "branch_office": "Sohna / Gurgaon — Delhi NCR Dispatch Desk, Haryana",
    "working_hours": "Mon – Sat: 8:00 AM – 9:00 PM IST • 24×7 En-Route Support",
    "gst_note": "GST & E-Way Bill Compliant Freight Carrier",
    "footer_note": "© Beniwal Logistics • beniwallogistics.com",
    "show_stats": True,
    "show_services": True,
    "show_fleet": True,
    "show_corridors": True,
    "show_about": True,
    "show_contact_form": True,
    "stats": [
        {"label": "Active Freight Corridors", "value": "12+ States"},
        {"label": "On-Schedule POD Delivery", "value": "98.5%"},
        {"label": "Port & Industrial Hubs", "value": "JNPT • NCR • Baddi"},
        {"label": "Dedicated Fleet Tracking", "value": "24×7 GPS"},
    ],
    "services": [
        {
            "title": "Full Truckload (FTL) Pan-India",
            "description": "Direct factory-to-warehouse multi-axle movement across Maharashtra, NCR, Punjab, Uttarakhand, Haryana, and Gujarat.",
            "icon": "truck",
        },
        {
            "title": "JNPT & Port-to-Inland Movement",
            "description": "Priority import/export cargo clearance and linehaul connecting JNPT, Nhava Sheva, and Mundra ports to inland plants.",
            "icon": "anchor",
        },
        {
            "title": "Dedicated Contract Fleet",
            "description": "GPS-monitored owned commercial trucks assigned on recurring weekly lanes with fixed transit SLAs and verified drivers.",
            "icon": "shield",
        },
        {
            "title": "Vetted Market Vehicle Placement",
            "description": "Fast spot-market vehicle sourcing through screened fleet operators for peak seasonal dispatches and urgent loads.",
            "icon": "clock",
        },
    ],
    "fleet": [
        {
            "title": "Owned Commercial Heavy Fleet",
            "capacity": "20 ft – 32 ft MXL / Trailers",
            "route_focus": "Mumbai • Haridwar • Ludhiana • Jammu",
            "highlights": "24×7 GPS telemetry, timely preventive servicing, experienced highway drivers.",
        },
        {
            "title": "32 ft Single & Multi-Axle Closed Containers",
            "capacity": "7 MT – 18 MT",
            "route_focus": "Bhiwandi • Sohna • Faridabad • Vapi",
            "highlights": "Weather-proof palletized FMCG, auto-component, and pharma cargo handling.",
        },
        {
            "title": "Open Body & Industrial Trailers",
            "capacity": "21 MT – 35 MT",
            "route_focus": "JNPT • Baddi • Chandigarh • Ahmedabad",
            "highlights": "Heavy machinery, steel coils, packaging rolls, and project consignments.",
        },
    ],
    "corridors": [
        {
            "origin": "Bhiwandi / JNPT Mumbai",
            "destination": "Delhi NCR / Sohna / Faridabad",
            "transit_note": "Daily scheduled dispatch • Express FTL",
        },
        {
            "origin": "Mumbai / Khopoli",
            "destination": "Ludhiana / Jalandhar / Amritsar",
            "transit_note": "Punjab industrial & export belt",
        },
        {
            "origin": "Haridwar / Bhagwanpur / Roorkee",
            "destination": "JNPT / Bhiwandi / Kandivali",
            "transit_note": "Uttarakhand FMCG & industrial return lane",
        },
        {
            "origin": "Vapi / Baroda / Gandhidham",
            "destination": "Zirakpur / Baddi / Jammu",
            "transit_note": "Gujarat–North pharma & chemical corridor",
        },
        {
            "origin": "Bhiwandi / Vasai",
            "destination": "Ambala / Kurukshetra / Patiala",
            "transit_note": "Reliable round-trip fleet availability",
        },
        {
            "origin": "Gurgaon / Manesar",
            "destination": "Pune / Chakan / Vapi",
            "transit_note": "Auto & manufacturing component linehaul",
        },
    ],
}


def serialize_settings(doc: dict, form_token: Optional[str] = None) -> WebsiteSettingsOut:
    data = {**DEFAULT_WEBSITE_SETTINGS, **doc}
    data.pop("_id", None)
    data.pop("key", None)
    if form_token is not None:
        return WebsitePublicOut(**data, form_token=form_token)
    return WebsiteSettingsOut(**data)


def serialize_inquiry(doc: dict) -> InquiryOut:
    return InquiryOut(
        id=str(doc["_id"]),
        name=doc["name"],
        company=doc.get("company"),
        phone=doc["phone"],
        email=doc.get("email"),
        from_location=doc["from_location"],
        to_location=doc["to_location"],
        vehicle_type=doc.get("vehicle_type"),
        weight_or_load=doc.get("weight_or_load"),
        message=doc.get("message"),
        status=doc.get("status", "NEW"),
        admin_notes=doc.get("admin_notes"),
        created_at=doc.get("created_at"),
        updated_at=doc.get("updated_at"),
    )
