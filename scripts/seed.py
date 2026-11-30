"""Seed the configured database with synthetic reference data.

Usage: python scripts/seed.py [--reset]
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.seed.seed import seed_all  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed PikSetu reference data")
    parser.add_argument("--reset", action="store_true", help="delete existing rows first")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as session:
        counts = seed_all(session, reset=args.reset)

    if settings.is_sqlite:
        print(f"database: {settings.database_url}")
    else:
        # Never print a non-SQLite URL: it may carry credentials or a host DSN.
        print("database: <non-sqlite configured>")
    for table, count in counts.items():
        print(f"{table}: {count}")


if __name__ == "__main__":
    main()
