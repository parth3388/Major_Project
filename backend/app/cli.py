"""Operational commands: `python -m app.cli <command>` (run from backend/)."""

import argparse
import sys

from sqlalchemy import select

from app.db import get_sessionmaker
from app.enums import Role
from app.models import User
from app.services.sessions import purge_expired


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("purge-expired", help="delete events of sessions past retention")
    role = sub.add_parser("set-role", help="change a user's role")
    role.add_argument("email")
    role.add_argument("role", choices=[r.value for r in Role])
    args = parser.parse_args(argv)

    with get_sessionmaker()() as db:
        if args.command == "purge-expired":
            print(f"Purged {purge_expired(db)} expired session(s).")
            return 0
        user = db.scalar(select(User).where(User.email == args.email.lower()))
        if user is None:
            print("No such user.", file=sys.stderr)
            return 1
        user.role = Role(args.role)
        db.commit()
        print(f"Role updated to {args.role}.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
