#!/usr/bin/env python3
"""
Reset any Kept user's password locally from the Mac terminal (for Owner/Admin recovery).

Usage:
  uv --directory services/api run python ../../scripts/reset_password.py <username> --password <new_password>
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "services" / "api"
sys.path.insert(0, str(API_DIR))

from app.core.auth import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.entities import User  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset a Kept user password locally")
    parser.add_argument("username", help="Username to reset (case-insensitive)")
    parser.add_argument("--password", help="New password (6+ chars). Prompts if omitted.")
    args = parser.parse_args()

    new_pw = args.password or getpass.getpass("New password (6+ chars): ")
    if len(new_pw) < 6:
        print("Error: password must be at least 6 characters.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        user = db.query(User).filter(User.username == args.username.strip().lower()).first()
        if not user:
            print(f"Error: user '{args.username}' not found.", file=sys.stderr)
            return 1
        user.password_hash = hash_password(new_pw)
        user.is_active = True
        db.commit()
        print(f"Password updated for @{user.username} ({user.role}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
