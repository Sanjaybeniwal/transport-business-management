"""Seed initial admin user and ensure MongoDB indexes."""

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import close_client, ensure_indexes, get_database  # noqa: E402
from app.core.security import hash_password  # noqa: E402


async def seed_admin() -> None:
    settings = get_settings()
    db = get_database()
    await ensure_indexes(db)

    username = settings.DEFAULT_ADMIN_USERNAME.strip().lower()
    existing = await db.users.find_one({"username": username})
    if existing:
        print(f"Admin user '{username}' already exists (role={existing.get('role')}).")
    else:
        now = datetime.now(timezone.utc)
        await db.users.insert_one(
            {
                "username": username,
                "full_name": settings.DEFAULT_ADMIN_NAME,
                "email": None,
                "password_hash": hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                "role": "admin",
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }
        )
        print(f"Created admin user '{username}' (default password from .env).")

    await close_client()


if __name__ == "__main__":
    asyncio.run(seed_admin())
