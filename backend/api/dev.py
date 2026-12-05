"""Development tools (DEV_MODE=1 or a logged-in admin).

GET /api/dev/status                 -> {can_edit: bool}
POST /api/dev/cover_upload?campus=  multipart `image` -> saves the pack's cover image and sets cover_image.
PUT /api/dev/campus_data?campus=    JSON {buildings, nodes, edges, model?} -> validates, saves campus.json, re-imports DB, reloads campus.
"""
import json

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import select

from api import ApiError, campus_file_url, get_request_campus
from api.campus import _pack_file_url
from api.uploads import read_image
from db.models import Campus as CampusRow
from db.session import db_session
from services import campus_store
from services.auth import current_user, dev_or_admin_required
from services.campus_pack import CAMPUS_KEYS, PackError, import_pack, validate_pack

bp = Blueprint("dev", __name__)

COVER_EXTS = ("png", "jpg", "webp")


@bp.get("/dev/status")
def dev_status():
    user = current_user()
    can_edit = bool(current_app.config.get("DEV_MODE")) or (user is not None and user.role == "admin")
    return jsonify({"can_edit": can_edit})


@bp.put("/dev/campus_data")
@dev_or_admin_required
def save_campus_data():
    campus = get_request_campus()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError("bad_request", "Expected a JSON object.", 400)

    campus_payload = {
        "model": body["model"] if "model" in body else campus.model,
        "buildings": body.get("buildings"),
        "nodes": body.get("nodes"),
        "edges": body.get("edges"),
    }
    extra_keys = [k for k in body if k not in CAMPUS_KEYS and k != "room_rotations"]
    if extra_keys:
        raise ApiError("bad_request", f"Unknown keys: {', '.join(extra_keys)}", 400)

    campus_path = campus.pack_dir / "campus.json"
    branding_path = campus.pack_dir / "branding.json"
    if branding_path.is_file():
        branding = json.loads(branding_path.read_text(encoding="utf-8"))
    else:
        branding = dict(campus.branding)

    # Keep branding.highlights consistent if a highlighted node was deleted in the map editor.
    branding_changed = False
    if isinstance(body.get("room_rotations"), dict):
        valid_ids = {n.get("id") for n in (campus_payload.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
        cleaned_rots = {
            str(k): round(float(v), 1)
            for k, v in body["room_rotations"].items()
            if k in valid_ids and isinstance(v, (int, float))
        }
        if branding.get("room_rotations") != cleaned_rots:
            branding["room_rotations"] = cleaned_rots
            branding_changed = True
    if isinstance(branding.get("highlights"), list) and isinstance(campus_payload.get("nodes"), list):
        valid_named = {
            n.get("id") for n in campus_payload["nodes"]
            if isinstance(n, dict) and n.get("id") and n.get("name")
        }
        filtered = [h for h in branding["highlights"] if h in valid_named]
        if filtered != branding["highlights"]:
            branding["highlights"] = filtered
            branding_changed = True

    errors = validate_pack(campus_payload, branding)
    if errors:
        raise ApiError("invalid_pack", "; ".join(errors[:5]), 400)

    old_campus_text = campus_path.read_text(encoding="utf-8") if campus_path.is_file() else None
    old_branding_text = branding_path.read_text(encoding="utf-8") if branding_path.is_file() else None

    campus.pack_dir.mkdir(parents=True, exist_ok=True)
    campus_path.write_text(json.dumps(campus_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if branding_changed or not branding_path.is_file():
        branding_path.write_text(json.dumps(branding, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    db = db_session()
    try:
        import_pack(db, campus.slug, campus.pack_dir)
        db.commit()
    except (PackError, Exception) as exc:
        db.rollback()
        if old_campus_text is not None:
            campus_path.write_text(old_campus_text, encoding="utf-8")
        if old_branding_text is not None and (branding_changed or old_branding_text is not None):
            branding_path.write_text(old_branding_text, encoding="utf-8")
        if isinstance(exc, PackError):
            raise ApiError("invalid_pack", str(exc), 400)
        raise

    reloaded = campus_store.reload_campus(campus.slug) or get_request_campus()
    data = reloaded.to_json()
    data["logo_url"] = _pack_file_url(reloaded, "logo", "logo")
    return jsonify(data)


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
