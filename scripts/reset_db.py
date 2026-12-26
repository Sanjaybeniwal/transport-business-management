"""CLI helper to clear operational MongoDB collections while preserving users & site settings."""

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import (  # noqa: E402
    close_client,
    get_database,
    reset_operational_data,
)


async def run_reset(include_credit_cards: bool, include_km_rules: bool) -> None:
    settings = get_settings()
    db = get_database()
    deleted_counts = await reset_operational_data(
        db,
        include_credit_cards=include_credit_cards,
        include_km_rules=include_km_rules,
    )
    print(f"Reset Complete for DB '{settings.DATABASE_NAME}':")
    for col, count in deleted_counts.items():
        print(f"  {col}: {count} deleted")
    print(f"Total deleted: {sum(deleted_counts.values())}")
    await close_client()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reset operational ledger data in MongoDB (preserves users & site settings)."
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm deletion without interactive prompt.",
    )
    parser.add_argument(
        "--include-credit-cards",
        action="store_true",
        help="Also delete credit cards, monthly snapshots, and transactions.",
    )
    parser.add_argument(
        "--include-km-rules",
        action="store_true",
        help="Also delete effective-dated KM rate rules.",
    )
    args = parser.parse_args()

    if not args.yes:
        reply = input("Type RESET to delete all operational data from MongoDB: ").strip()
        if reply.upper() != "RESET":
            print("Aborted.")
            sys.exit(1)

    asyncio.run(
        run_reset(
            include_credit_cards=args.include_credit_cards,
            include_km_rules=args.include_km_rules,
        )
    )


if __name__ == "__main__":
    main()
