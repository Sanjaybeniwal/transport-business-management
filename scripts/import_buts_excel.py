"""CLI helper to import a BUTS-format .xlsx workbook into MongoDB."""

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import close_client, ensure_indexes, get_database  # noqa: E402
from app.services.excel_service import import_buts_workbook  # noqa: E402


async def run_import(xlsx_path: Path, financial_year: str) -> None:
    if not xlsx_path.exists():
        raise FileNotFoundError(f"Workbook not found: {xlsx_path}")
    settings = get_settings()
    db = get_database()
    await ensure_indexes(db)
    admin = await db.users.find_one({"username": settings.DEFAULT_ADMIN_USERNAME})
    if not admin:
        raise RuntimeError("Run scripts/seed_admin.py first so an admin user exists.")

    result = await import_buts_workbook(
        db=db,
        file_bytes=xlsx_path.read_bytes(),
        user_id=admin["_id"],
        financial_year=financial_year,
    )
    print("Import Complete:")
    for k, v in result["counts"].items():
        print(f"  {k}: {v}")
    if result["warnings"]:
        print("Warnings:")
        for w in result["warnings"]:
            print(f"  - {w}")
    await close_client()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: ./venv/bin/python ../scripts/import_buts_excel.py <path-to.xlsx> [FY]")
        sys.exit(1)
    fy = sys.argv[2] if len(sys.argv) > 2 else "2026-27"
    asyncio.run(run_import(Path(sys.argv[1]), fy))
