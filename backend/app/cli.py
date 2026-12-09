"""Small admin commands run on the server, for what the web UI deliberately cannot do.

    python -m app.cli set-role someone@example.com admin

The first administrator has to be created this way: nobody can make themselves an admin through the
API, and there is no email verification that would make "register as this address" trustworthy.
"""

import argparse
import sys

from sqlalchemy import select

from app.db.session import get_sessionmaker
from app.models import User, UserRole
from app.services import audit


def set_role(email: str, role: UserRole) -> str:
    with get_sessionmaker()() as db:
        user = db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None:
            raise SystemExit(f"No account with email {email!r}.")
        previous = user.role
        user.role = role
        audit.record(
            db,
            "admin.role_set_cli",
            entity_type="user",
            entity_id=user.id,
            details={"target_email": user.email, "from": previous.value, "to": role.value},
        )
        db.commit()
        return f"{user.email}: {previous.value} -> {role.value}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("set-role", help="Set an account's role")
    cmd.add_argument("email")
    cmd.add_argument("role", choices=[r.value for r in UserRole])
    args = parser.parse_args(argv)
    print(set_role(args.email, UserRole(args.role)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
