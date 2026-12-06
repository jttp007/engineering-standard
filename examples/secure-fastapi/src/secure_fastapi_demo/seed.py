"""Interactive local-only account seeding; never accepts a password as a CLI argument."""

from __future__ import annotations

import argparse
import getpass
import os
import re
from pathlib import Path

from secure_fastapi_demo.database import connection, initialize_database
from secure_fastapi_demo.security import hash_password

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,64}$")
ALLOWED_ROLES = {"viewer", "editor", "admin"}


def seed_user(
    database_path: str | Path,
    tenant_name: str,
    username: str,
    password: str,
    role: str,
) -> None:
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError(
            "username must be 3-64 ASCII letters, numbers, dots, dashes, or underscores"
        )
    if len(password) < 15 or len(password) > 1024:
        raise ValueError("password must be between 15 and 1024 characters")
    if role not in ALLOWED_ROLES:
        raise ValueError("role is not supported")
    if not tenant_name.strip() or len(tenant_name) > 100:
        raise ValueError("tenant name must contain 1-100 non-whitespace characters")

    initialize_database(database_path)
    password_hash = hash_password(password)
    with connection(database_path) as conn:
        conn.execute(
            "INSERT INTO tenants(name) VALUES (?) ON CONFLICT(name) DO NOTHING",
            (tenant_name,),
        )
        tenant = conn.execute("SELECT id FROM tenants WHERE name = ?", (tenant_name,)).fetchone()
        conn.execute(
            "INSERT INTO users(tenant_id, username, password_hash, role) VALUES (?, ?, ?, ?)",
            (tenant["id"], username.lower(), password_hash, role),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a synthetic local demo account")
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", choices=sorted(ALLOWED_ROLES), default="viewer")
    args = parser.parse_args()

    password = getpass.getpass("Synthetic demo password (minimum 15 characters): ")
    confirmation = getpass.getpass("Repeat password: ")
    if password != confirmation:
        parser.error("passwords do not match")

    database_path = os.environ.get("ENGINEERING_STANDARD_DB", "secure-demo.sqlite3")
    try:
        seed_user(database_path, args.tenant, args.username, password, args.role)
    except Exception as exc:
        parser.error(str(exc))
    print("Synthetic local demo account created.")


if __name__ == "__main__":
    main()
