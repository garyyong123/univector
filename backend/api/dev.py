"""Development tools (DEV_MODE=1 or a logged-in admin).

POST /api/dev/cover_upload?campus=  multipart `image` -> saves the pack's cover image and sets cover_image.
"""
import json

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from api import campus_file_url, get_request_campus
from api.uploads import read_image
from db.models import Campus as CampusRow
from db.session import db_session
from services import campus_store
from services.auth import dev_or_admin_required

bp = Blueprint("dev", __name__)

COVER_EXTS = ("png", "jpg", "webp")


@bp.post("/dev/cover_upload")
@dev_or_admin_required
def cover_upload():
    campus = get_request_campus()
    data, kind = read_image(request.files.get("image"))  # kind: png / jpg / webp (from the file header)
    name = f"cover.{kind}"

    # One cover per pack: remove covers with another extension so the folder never holds two.
    for ext in COVER_EXTS:
        old = campus.pack_dir / f"cover.{ext}"
        if ext != kind and old.is_file():
            old.unlink()
    campus.pack_dir.mkdir(parents=True, exist_ok=True)
    (campus.pack_dir / name).write_bytes(data)

    # Runtime value lives in MySQL ...
    db = db_session()
    row = db.scalar(select(CampusRow).where(CampusRow.slug == campus.slug))
    row.cover_image = name
    db.commit()
    # ... and the pack's branding.json is kept in step, so a later re-import keeps the cover.
    branding_path = campus.pack_dir / "branding.json"
    if branding_path.is_file():
        branding = json.loads(branding_path.read_text(encoding="utf-8"))
        branding["cover_image"] = name
        branding_path.write_text(json.dumps(branding, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    campus_store.reload_campus(campus.slug)
    return jsonify({"saved": name, "url": campus_file_url(campus, "cover")}), 201
