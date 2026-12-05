"""Campus data and campus files: /api/health, /api/campuses, /api/campus, file endpoints, /api/refs."""
from pathlib import Path

from flask import Blueprint, jsonify, request, send_from_directory
from sqlalchemy import select

from api import ApiError, campus_file_url, get_request_campus
from db.models import Campus as CampusRow
from db.session import db_session
from services import campus_store
from services.auth import current_user

bp = Blueprint("campus", __name__)

# Sub-folders of a pack that /api/campus/images/<path> may serve.
IMAGE_DIRS = ("landmark_refs", "test", "test_signs", "plots")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MODEL_EXTS = {".glb", ".gltf"}


def safe_relative_path(raw: str) -> Path:
    """Reject absolute paths, '..', backslashes and drive letters (path traversal)."""
    if not raw or "\\" in raw or raw.startswith("/") or ":" in raw or "\x00" in raw:
        raise ApiError("bad_path", "Invalid file path.", 400)
    parts = raw.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ApiError("bad_path", "Invalid file path.", 400)
    return Path(*parts)


def send_pack_file(pack_dir: Path, rel: Path):
    path = (pack_dir / rel).resolve()
    if pack_dir.resolve() not in path.parents or not path.is_file():
        raise ApiError("not_found", "File not found.", 404)
    return send_from_directory(pack_dir, rel.as_posix(), max_age=3600)


def campus_summary(campus, is_admin_listing: bool = False, row: CampusRow = None) -> dict:
    b = campus.branding if campus is not None else row.branding
    slug = campus.slug if campus is not None else row.slug
    logo_url = None
    pack_dir = campus_store.get_store().campuses_dir / slug
    if b.get("logo") and (pack_dir / b["logo"]).is_file():
        logo_url = f"/api/campus/logo?campus={slug}"
    item = {
        "slug": slug,
        "name": b.get("name"),
        "short_name": b.get("short_name"),
        "logo_url": logo_url,
        "primary_color": b.get("primary_color"),
        "languages": b.get("languages"),
        "default": row.is_default if row is not None else slug == campus_store.default_slug(),
    }
    if is_admin_listing:
        item["status"] = row.status if row is not None else campus.status
    return item


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "campuses": len(campus_store.list_campuses())})


@bp.get("/campuses")
def list_campuses():
    user = current_user()
    if request.args.get("all") == "1" and user is not None and user.role == "admin":
        rows = db_session().scalars(select(CampusRow).order_by(CampusRow.slug)).all()
        return jsonify([campus_summary(None, True, row) for row in rows])
    return jsonify([campus_summary(c) for c in campus_store.list_campuses()])


@bp.get("/campus")
def get_campus():
    campus = get_request_campus()
    data = campus.to_json()
    data["logo_url"] = campus_summary(campus)["logo_url"]
    return jsonify(data)


@bp.get("/campus/logo")
def campus_logo():
    campus = get_request_campus()
    logo = campus.branding.get("logo")
    if not logo:
        raise ApiError("not_found", "This campus has no logo.", 404)
    return send_pack_file(campus.pack_dir, safe_relative_path(logo))


@bp.get("/campus/images/<path:file_path>")
def campus_image(file_path: str):
    campus = get_request_campus()
    rel = safe_relative_path(file_path)
    if rel.parts[0] not in IMAGE_DIRS or rel.suffix.lower() not in IMAGE_EXTS:
        raise ApiError("bad_path", "Only campus images can be served here.", 400)
    return send_pack_file(campus.pack_dir, rel)


@bp.get("/campus/models/<path:filename>")
def campus_model(filename: str):
    campus = get_request_campus()
    rel = safe_relative_path(filename)
    if len(rel.parts) != 1 or rel.suffix.lower() not in MODEL_EXTS:
        raise ApiError("bad_path", "Only .glb / .gltf model files can be served here.", 400)
    return send_pack_file(campus.pack_dir, Path("models") / rel)


def list_images(folder: Path) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


@bp.get("/refs")
def refs():
    campus = get_request_campus()
    result = []
    for lm in campus.landmarks:
        names = list_images(campus.pack_dir / "landmark_refs" / lm["id"])
        result.append({
            "landmark_id": lm["id"],
            "node_id": lm["node_id"],
            "images": [campus_file_url(campus, "image", f"landmark_refs/{lm['id']}/{n}") for n in names],
        })
    return jsonify({"campus": campus.slug, "landmarks": result})
