"""FastAPI entrypoint for BUTS Transport Business Management System."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.bot_protection import BotProtectionMiddleware
from app.core.config import get_settings
from app.core.database import close_client, ensure_indexes, get_database
from app.routers import (
    auth,
    brokerage,
    credit_cards,
    drivers,
    fuel_pumps,
    health,
    own_fleet,
    parties,
    profile,
    reports,
    routes,
    self_balances,
    settlements,
    users,
    vehicles,
    website,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize MongoDB indexes on startup and close client on shutdown."""
    db = get_database()
    await ensure_indexes(db)
    yield
    await close_client()


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(BotProtectionMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(users.router, prefix=API_PREFIX)
app.include_router(vehicles.router, prefix=API_PREFIX)
app.include_router(drivers.router, prefix=API_PREFIX)
app.include_router(parties.router, prefix=API_PREFIX)
app.include_router(routes.router, prefix=API_PREFIX)
app.include_router(brokerage.router, prefix=API_PREFIX)
app.include_router(settlements.router, prefix=API_PREFIX)
app.include_router(own_fleet.router, prefix=API_PREFIX)
app.include_router(fuel_pumps.router, prefix=API_PREFIX)
app.include_router(self_balances.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(website.router, prefix=API_PREFIX)
app.include_router(profile.router, prefix=API_PREFIX)
app.include_router(credit_cards.router, prefix=API_PREFIX)
