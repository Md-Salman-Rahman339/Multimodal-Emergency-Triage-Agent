"""CLI wrapper for seeding synthetic academic fixtures into SQLite."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

from triage.config.settings import Settings
from triage.storage.db import init_db
from triage.storage.seed import SeedDataError, seed_database


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Seed a local SQLite database with synthetic triage fixtures."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="SQLite database path (defaults to DB_PATH from settings/.env)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing graph/ and optional protocols/ fixtures",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing data-table rows before seeding (destructive)",
    )
    parser.add_argument(
        "--init-only",
        action="store_true",
        help="Create/apply the schema only and exit without loading fixtures",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db_path = args.db_path if args.db_path is not None else Settings().db_path
    try:
        if args.init_only:
            init_db(db_path)
            print(f"Initialized SQLite schema at {db_path}")
            return 0
        summary = seed_database(db_path, args.data_dir, reset=args.reset)
    except (SeedDataError, sqlite3.Error, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Seeded SQLite database at {db_path}")
    for name, count in summary.items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
