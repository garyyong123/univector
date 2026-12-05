"""Import a campus pack from backend/campuses/<slug>/ into MySQL (one transaction).

    python backend/tools/import_campus.py demo-mini --publish --default

The pack is validated first; an existing campus with the same slug is replaced.
On any error everything is rolled back and the database is unchanged.
"""
import argparse
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
from _bootstrap import open_database
from config import Config
from db.session import session_scope
from services.campus_pack import PackError, import_pack


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", help="campus pack folder name, e.g. demo-mini")
    parser.add_argument("--publish", action="store_true", help="mark the campus as published")
    parser.add_argument("--default", action="store_true", help="make it the default campus")
    parser.add_argument("--dir", type=Path, help="pack folder (default: backend/campuses/<slug>)")
    args = parser.parse_args()

    pack_dir = args.dir or Config.CAMPUSES_DIR / args.slug
    open_database()
    try:
        with session_scope() as session:
            campus = import_pack(session, args.slug, pack_dir, publish=args.publish, make_default=args.default)
            status, default = campus.status, campus.is_default
    except PackError as exc:
        print(f"Import of '{args.slug}' failed, nothing was changed:", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)
    print(f"imported '{args.slug}' from {pack_dir} (status={status}, default={default})")
    print("Restart the Flask server (or call reload_campus) to serve the new data.")


if __name__ == "__main__":
    main()
