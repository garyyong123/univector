"""Vercel Python serverless entry point for the UniVector Flask API.

On Vercel (no DATABASE_URL configured), automatically creates and seeds a SQLite
database in /tmp/univector.db from the bundled campus packs on cold start.
"""
import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
# Ensure backend/ precedes repo root and avoid shadowing backend/api with Vercel's root api/ folder.
if str(BACKEND_DIR) in sys.path:
    sys.path.remove(str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR))
sys.modules.pop("api", None)

from db.models import Base  # noqa: E402
from db.session import init_engine, session_scope  # noqa: E402
from services.campus_pack import import_pack  # noqa: E402

TMP_DB_PATH = Path(tempfile.gettempdir()) / "univector.db"


def _ensure_vercel_db() -> str:
    """Use DATABASE_URL if configured, otherwise bootstrap /tmp/univector.db from campus packs."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return url

    sqlite_url = f"sqlite:///{TMP_DB_PATH.as_posix()}"
    os.environ["DATABASE_URL"] = sqlite_url

    if not TMP_DB_PATH.exists():
        engine = init_engine(sqlite_url)
        Base.metadata.create_all(engine)
        campuses_dir = BACKEND_DIR / "campuses"
        packs = sorted(p.name for p in campuses_dir.iterdir() if p.is_dir() and (p / "campus.json").is_file())
        default_slug = "xmum" if "xmum" in packs else (packs[0] if packs else None)
        with session_scope() as session:
            for slug in packs:
                import_pack(
                    session,
                    slug,
                    campuses_dir / slug,
                    publish=True,
                    make_default=(slug == default_slug),
                )
    return sqlite_url


_db_url = _ensure_vercel_db()

from app import create_app  # noqa: E402

app = create_app({"DATABASE_URL": _db_url})
