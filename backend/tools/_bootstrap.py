"""Shared setup for the CLI tools: put backend/ on sys.path and open the database from .env."""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Config  # noqa: E402
from db.session import init_engine  # noqa: E402


def open_database(url: str | None = None):
    """Initialise the engine from DATABASE_URL (or `url`) and return it."""
    url = url or Config.DATABASE_URL
    if not url:
        sys.exit("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return init_engine(url)
