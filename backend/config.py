"""Application configuration, read from environment variables (and the repo-root .env file)."""
import os
import secrets
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent

# .env lives at the repository root; real environment variables win over it.
load_dotenv(REPO_ROOT / ".env", override=False)


def env_flag(name: str, default: bool = False) -> bool:
    """Read a boolean flag such as DEV_MODE=1 / true / yes."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Flask config object. Tests pass overrides to create_app() instead of editing this."""

    DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
    TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()
    DEV_MODE = env_flag("DEV_MODE")
    PRODUCTION = env_flag("PRODUCTION")
    CAMPUSES_DIR = Path(os.environ.get("CAMPUSES_DIR") or BACKEND_DIR / "campuses")
    # Built frontend (`npm run build`); Flask serves its pages when it exists (production, no Vite).
    FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST") or REPO_ROOT / "frontend" / "dist")

    SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
    if not SECRET_KEY:
        if PRODUCTION:
            sys.exit("SECRET_KEY must be set in .env when PRODUCTION=1")
        # Development fallback: a random key per process (sessions reset on restart).
        SECRET_KEY = secrets.token_hex(32)
        print("[config] SECRET_KEY not set: using a random key for this run.", file=sys.stderr)

    # Session cookie: httpOnly, SameSite=Lax, Secure only in production (needs HTTPS).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = PRODUCTION
    SESSION_COOKIE_NAME = "univector_session"

    # Upload limit for images / audio (bytes).
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    JSON_SORT_KEYS = False

    # Login lockout: N failures per username+IP lock it for LOCKOUT_SECONDS.
    LOGIN_MAX_FAILURES = 5
    LOGIN_LOCKOUT_SECONDS = 5 * 60

    # Height of one floor in metres (world.y = floor * FLOOR_HEIGHT).
    FLOOR_HEIGHT = 4.0
