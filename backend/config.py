"""App configuration, read once from environment / .env (python-dotenv)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool(name, default="0"):
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


PORT = int(os.getenv("PORT", "5000"))
DEV_MODE = _bool("DEV_MODE", "1")
# Campus packs: one folder per school under campuses/<campus_id>/
CAMPUSES_DIR = BASE_DIR / os.getenv("CAMPUSES_DIR", "campuses")
CAMPUS_ID = os.getenv("CAMPUS_ID", "demo-mini")  # default pack when a request has no ?campus=
# Shared, campus-independent files only
DATA_DIR = BASE_DIR / "data"
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
SPEECH_API_KEY = os.getenv("SPEECH_API_KEY", "")
MAX_UPLOAD_MB = 16
