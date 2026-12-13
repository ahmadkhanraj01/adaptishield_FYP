"""Create an Admin account.

Usage:
    python -m backend.create_admin

There are no default accounts. Run this once after ``alembic upgrade head``.
The password is read with getpass unless ``--password`` is supplied.
"""
from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.auth import hash_password
from backend.db.models import User
from backend.db.session import get_session_factory


def create_admin(
    session: Session, name: str, email: str, password: str
) -> User:
    """Add one Admin and commit. Raises ValueError for bad or duplicate input."""
    name = name.strip()
    email = email.strip().lower()
    if not name:
        raise ValueError("name is required")
    if not email or "@" not in email:
        raise ValueError("a valid email is required")
    if not password:
        raise ValueError("password is required")
    existing = session.scalar(
        select(User).where(func.lower(User.email) == email)
    )
    if existing is not None:
        raise ValueError("an account with that email already exists")

    user = User(
        name=name,
        email=email,
        role="admin",
        password_hash=hash_password(password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create an AdaptiShield Admin account."
    )
    parser.add_argument("--name", help="display name")
    parser.add_argument("--email", help="login email")
    parser.add_argument(
        "--password",
        help="password (omit to be prompted; avoids shell history)",
    )
    args = parser.parse_args(argv)

    name = args.name or input("Name: ")
    email = args.email or input("Email: ")
    password = args.password or getpass.getpass("Password: ")

    session = get_session_factory()()
    try:
        user = create_admin(session, name, email, password)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except SQLAlchemyError:
        print(
            "Database error. Has 'alembic upgrade head' been run?",
            file=sys.stderr,
        )
        return 1
    finally:
        session.close()

    print(f"Created admin {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
