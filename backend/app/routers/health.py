"""Health check endpoints."""

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.config import get_settings
from app.core.database import get_database

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(db: AsyncIOMotorDatabase = Depends(get_database)) -> dict:
    """Verify API and MongoDB connectivity."""
    settings = get_settings()
    mongo_ok = False
    try:
        ping = await db.command("ping")
        mongo_ok = ping.get("ok") == 1
    except Exception:
        mongo_ok = False

    return {
        "status": "ok" if mongo_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database": "connected" if mongo_ok else "disconnected",
    }
