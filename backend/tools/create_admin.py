"""Create the first admin account (there is no default password anywhere in the code).

    python backend/tools/create_admin.py                 # prompts for username, email, password
    python backend/tools/create_admin.py --reset         # existing user: new password + admin role

Non-interactive: set ADMIN_USERNAME, ADMIN_EMAIL and ADMIN_PASSWORD in the environment.
"""
import argparse
import getpass
import os
import sys

import _bootstrap  # noqa: F401
from _bootstrap import open_database
from api import ApiError
from db.session import session_scope
from services.auth import MIN_PASSWORD_LENGTH, create_user, find_user, validate_registration
from werkzeug.security import generate_password_hash


def ask(prompt: str, env: str, secret: bool = False) -> str:
    value = os.environ.get(env, "").strip() if not secret else os.environ.get(env, "")
    if value:
        return value
    if not sys.stdin.isatty():
        sys.exit(f"{env} is not set and there is no terminal to ask.")
    if not secret:
        return input(prompt).strip()
    first = getpass.getpass(prompt)
    if getpass.getpass("Repeat password: ") != first:
        sys.exit("Passwords do not match.")
    return first


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="if the user exists, set a new password and make it admin")
    args = parser.parse_args()

    username = ask("Admin username: ", "ADMIN_USERNAME")
    email = ask("Admin email: ", "ADMIN_EMAIL")
    password = ask(f"Password (min {MIN_PASSWORD_LENGTH} chars): ", "ADMIN_PASSWORD", secret=True)

    open_database()
    try:
        with session_scope() as session:
            existing = find_user(session, username)
            if existing is not None:
                if not args.reset:
                    sys.exit(f"User '{username}' already exists. Use --reset to change its password and make it admin.")
                validate_registration(username, email, password)
                existing.password_hash = generate_password_hash(password)
                existing.role = "admin"
                print(f"updated '{username}': role=admin, new password set")
            else:
                create_user(session, username, email, password, role="admin")
                print(f"created admin '{username}'")
    except ApiError as exc:
        sys.exit(f"{exc.code}: {exc.message}")


if __name__ == "__main__":
    main()
