"""Async MongoDB connection and index management."""

from typing import Dict, Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import get_settings

_client: Optional[AsyncIOMotorClient] = None

OPERATIONAL_COLLECTIONS = (
    "brokerage_trips",
    "own_vehicle_trips",
    "round_trip_cycles",
    "vehicle_expenses",
    "vehicle_fy_baselines",
    "fuel_transactions",
    "fuel_pumps",
    "self_vehicle_balances",
    "vehicles",
    "parties",
    "drivers",
    "routes",
)

CREDIT_CARD_COLLECTIONS = (
    "credit_card_transactions",
    "credit_card_months",
    "credit_cards",
)


def get_client() -> AsyncIOMotorClient:
    """Return singleton Motor client."""
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncIOMotorClient(settings.MONGODB_URL)
    return _client


def get_database() -> AsyncIOMotorDatabase:
    """Return configured MongoDB database instance."""
    settings = get_settings()
    return get_client()[settings.DATABASE_NAME]


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create required MongoDB indexes idempotently."""
    await db.users.create_index("username", unique=True)
    await db.vehicles.create_index("vehicle_no", unique=True)
    await db.vehicles.create_index("ownership_type")
    await db.drivers.create_index("name")
    await db.parties.create_index("name", unique=True)
    await db.routes.create_index([("origin", 1), ("destination", 1)], unique=True)
    await db.brokerage_trips.create_index(
        [("financial_year", 1), ("s_no", 1)], unique=True
    )
    await db.own_vehicle_trips.create_index(
        [("vehicle_no", 1), ("financial_year", 1), ("s_no", 1)], unique=True
    )
    await db.round_trip_cycles.create_index([("vehicle_no", 1), ("financial_year", 1)])
    await db.vehicle_expenses.create_index([("vehicle_no", 1), ("financial_year", 1)])
    await db.vehicle_fy_baselines.create_index(
        [("vehicle_no", 1), ("financial_year", 1)], unique=True
    )
    await db.fuel_pumps.create_index("name", unique=True)
    await db.fuel_transactions.create_index([("pump_id", 1), ("tx_date", 1)])
    await db.self_vehicle_balances.create_index("s_no")
    await db.site_settings.create_index("key", unique=True)
    await db.site_inquiries.create_index([("created_at", -1)])
    await db.km_rate_rules.create_index(
        [("vehicle_no", 1), ("effective_from", 1)], unique=True
    )
    await db.credit_cards.create_index("card_label", unique=True)
    await db.credit_cards.create_index("display_order")
    await db.credit_card_months.create_index(
        [("card_id", 1), ("billing_month", 1)], unique=True
    )
    await db.credit_card_transactions.create_index(
        [("card_id", 1), ("billing_month", 1), ("tx_date", -1)]
    )


async def reset_operational_data(
    db: AsyncIOMotorDatabase,
    include_credit_cards: bool = False,
    include_km_rules: bool = False,
) -> Dict[str, int]:
    """Delete documents from operational collections while preserving users and site settings."""
    targets = list(OPERATIONAL_COLLECTIONS)
    if include_credit_cards:
        targets.extend(CREDIT_CARD_COLLECTIONS)
    if include_km_rules:
        targets.append("km_rate_rules")

    deleted_counts: Dict[str, int] = {}
    for col in targets:
        res = await db[col].delete_many({})
        deleted_counts[col] = int(res.deleted_count)
    return deleted_counts


async def close_client() -> None:
    """Close Motor client on shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
