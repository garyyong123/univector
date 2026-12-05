"""Export a campus from MySQL back to a campus pack (campus.json + branding.json).

    python backend/tools/export_campus.py demo-mini                 # writes backend/campuses/demo-mini/
    python backend/tools/export_campus.py demo-mini --out C:/tmp/x  # writes somewhere else

Images and models already live in the pack folder on disk; only the JSON files are written.
"""
import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
from _bootstrap import open_database
from config import Config
from db.session import session_scope
from services.campus_pack import PackError, export_pack


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug")
    parser.add_argument("--out", type=Path, help="output folder (default: backend/campuses/<slug>)")
    args = parser.parse_args()

    open_database()
    try:
        with session_scope() as session:
            out = export_pack(session, args.slug, args.out or Config.CAMPUSES_DIR / args.slug)
    except PackError as exc:
        sys.exit(str(exc))
    print(f"exported '{args.slug}' to {out}")


if __name__ == "__main__":
    main()
