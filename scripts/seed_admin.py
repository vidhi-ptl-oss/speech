"""Seed or promote an administrator account from environment/CLI."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.models.entities import User  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote a VoxSense AI admin user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="System Administrator")
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        email = args.email.strip().lower()
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.role = "admin"
            user.password_hash = hash_password(args.password)
            user.is_active = True
            db.commit()
            print(f"Promoted existing user '{email}' to admin.")
        else:
            db.add(
                User(
                    full_name=args.name,
                    email=email,
                    password_hash=hash_password(args.password),
                    role="admin",
                    is_active=True,
                )
            )
            db.commit()
            print(f"Created admin user '{email}'.")


if __name__ == "__main__":
    main()
