"""Demo data from the command line.

    python -m app.seed                      seed an empty database (else skip)
    python -m app.seed reset --yes          replace ALL data with the demo data
    python -m app.seed reset --yes --require-owner
                                            ...and fail if OWNER_* is not set
    python -m app.seed check                compare with a fresh seed

The database must be migrated to the latest revision (`alembic upgrade head`).
"""

import argparse
import sys

from sqlalchemy.exc import DBAPIError

from app.core.database import SessionLocal
from app.seed import SeedError, check, clear_book_cache, load, reset


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.seed", description="Demo data for the Bookstore API."
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("load", help="seed an empty database (the default)")
    reset_parser = commands.add_parser(
        "reset", help="delete all data and seed again (demo or development only)"
    )
    reset_parser.add_argument(
        "--yes", action="store_true", help="confirm that all data is deleted"
    )
    reset_parser.add_argument(
        "--require-owner",
        action="store_true",
        help="fail unless OWNER_EMAIL and OWNER_PASSWORD are set",
    )
    commands.add_parser("check", help="compare the database with a fresh seed")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    command = args.command or "load"
    if command == "reset" and not args.yes:
        print("reset deletes ALL data; add --yes to confirm", file=sys.stderr)
        return 2
    try:
        with SessionLocal() as db:
            if command == "load":
                if load(db):
                    print("Seeded the demo data")
                else:
                    print("The database already has data, nothing changed")
            elif command == "reset":
                reset(db, require_owner=args.require_owner)
                print("Reset the database to the demo data")
                print(clear_book_cache())
            else:
                if problems := check(db):
                    print("Check failed:", *problems, sep="\n  ", file=sys.stderr)
                    return 1
                print("Check passed: revision and row counts match the demo data")
    except SeedError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except DBAPIError as exc:
        # e.g. a lock timeout: the transaction was rolled back, nothing changed.
        print(f"Database error, nothing changed: {exc.orig}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
