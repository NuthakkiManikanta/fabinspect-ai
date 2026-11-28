"""Operator-only local first-run setup and database recovery commands."""
import argparse
from getpass import getpass
from pathlib import Path

from sqlalchemy import select, text

from backend.config import PROJECT, Settings
from backend.database import Database, User, copy_database
from backend.security import add_user


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    setup = sub.add_parser("setup-admin")
    setup.add_argument("username")
    for action in ("backup", "restore"):
        cmd = sub.add_parser(action)
        cmd.add_argument("source", type=Path)
        cmd.add_argument("destination", type=Path)
    args = parser.parse_args()
    runtime = Settings.from_env().runtime.resolve()
    if args.command == "setup-admin":
        password = getpass("Administrator password (12+ characters): ")
        if password != getpass("Confirm password: "):
            parser.error("Passwords do not match")
        if runtime == PROJECT or any(runtime.is_relative_to(PROJECT / name) for name in ("dataset", "checkpoints")):
            parser.error("Runtime must be outside protected assets")
        runtime.mkdir(parents=True, exist_ok=True)
        db = Database(runtime / "fabinspect.sqlite3")
        try:
            db.initialize()
            with db.transaction() as session:
                session.execute(text("BEGIN IMMEDIATE"))
                if session.scalar(select(User.id).limit(1)):
                    parser.error("The database already has users. Use authenticated administration.")
                add_user(session, args.username, password, "ADMIN")
        finally:
            db.engine.dispose()
        print("Initial administrator created.")
    else:
        if any(args.destination.resolve().is_relative_to(PROJECT / name) for name in ("dataset", "checkpoints")):
            parser.error("Destination must be outside protected assets")
        copy_database(args.source, args.destination)
        print("Created a verified SQLite copy at the new destination.")


if __name__ == "__main__":
    main()
