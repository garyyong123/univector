"""Campus data and campus files: /api/health, /api/campuses, /api/campus, /api/campus/overview, file endpoints."""
import os
from pathlib import Path
from typing import Optional

from flask import Blueprint, jsonify, request, send_from_directory
from sqlalchemy import select

from api import ApiError, campus_file_url, get_request_campus
from db.models import Campus as CampusRow
from db.session import db_session
from services import campus_store
from services.auth import current_user
from services.categories import category_group
from services.matching import normalize

bp = Blueprint("campus", __name__)

# Sub-folders of a pack that /api/campus/images/<path> may serve.
IMAGE_DIRS = ("plots",)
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


def _pack_file_url(campus, key: str, kind: str) -> Optional[str]:
    """URL of branding[key] (logo / cover_image) when that file exists in the pack, else None."""
    name = campus.branding.get(key)
    if not name:
        return None
    if os.environ.get("VERCEL"):
        return f"/campus-assets/{campus.slug}/{name}"
    if (campus.pack_dir / name).is_file():
        return campus_file_url(campus, kind)
    return None


def campus_summary(campus, with_status: bool = False) -> dict:
    """One entry of GET /api/campuses (also used by the landing page's campus cards)."""
    b = campus.branding
    item = {
        "slug": campus.slug,
        "name": b.get("name"),
        "short_name": b.get("short_name"),
        "logo_url": _pack_file_url(campus, "logo", "logo"),
        "primary_color": b.get("primary_color"),
        "languages": b.get("languages"),
        "default": campus.is_default,
        "university": campus.university,
        "location": b.get("location"),
        "description": b.get("description"),
        "cover_url": _pack_file_url(campus, "cover_image", "cover"),
        "building_count": len(campus.buildings),
        "facility_count": campus.facility_count,
    }
    if with_status:
        item["status"] = campus.status
    return item


def matches_query(campus, query: str) -> bool:
    """?q= search: university, campus name (any language), short name, location, country."""
    b = campus.branding
    names = b.get("name") or {}
    fields = [campus.university, campus.campus_name, b.get("short_name"), b.get("location"), b.get("country"),
              *(v for v in names.values() if isinstance(v, str))]
    q = normalize(query)
    return any(q in normalize(f) for f in fields if f)


def place_summary(campus, node_id: str) -> dict:
    """Short description of a place for lists (highlights, starting points, search results)."""
    n = campus.nodes[node_id]
    building = campus.buildings_by_id.get(n.get("building")) if n.get("building") else None
    return {
        "node_id": node_id,
        "name": n.get("name"),
        "type": n["type"],
        "category": n.get("category"),
        "group": category_group(n.get("category") or (building or {}).get("category")),
        "building": n.get("building"),
        "building_name": building["name"] if building else None,
        "floor": n["floor"],
        "floor_label": str(building["floor_labels"].get(str(n["floor"]), n["floor"])) if building else None,
    }


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "campuses": len(campus_store.list_campuses())})


@bp.get("/campuses")
def list_campuses():
    user = current_user()
    query = (request.args.get("q") or "").strip()[:200]
    if request.args.get("all") == "1" and user is not None and user.role == "admin":
        store = campus_store.get_store()
        slugs = db_session().scalars(select(CampusRow.slug).order_by(CampusRow.slug)).all()
        campuses = [store.get_campus(s) or store.load_unpublished(s) for s in slugs]
        with_status = True
    else:
        campuses = campus_store.list_campuses()
        with_status = False
    if query:
        campuses = [c for c in campuses if c is not None and matches_query(c, query)]
    return jsonify([campus_summary(c, with_status) for c in campuses if c is not None])


@bp.get("/campus")
def get_campus():
    campus = get_request_campus()
    data = campus.to_json()
    data["logo_url"] = _pack_file_url(campus, "logo", "logo")
    return jsonify(data)


@bp.get("/campus/overview")
def campus_overview():
    """Everything the campus overview page (campus.html) shows before entering the 3D map."""
    campus = get_request_campus()
    b = campus.branding
    return jsonify({
        "slug": campus.slug,
        "university": campus.university,
        "campus_name": campus.campus_name,
        "location": b.get("location"),
        "country": b.get("country"),
        "description": b.get("description"),
        "cover_url": _pack_file_url(campus, "cover_image", "cover"),
        "stats": {
            "buildings": len(campus.buildings),
            "facilities": campus.facility_count,
            "indoor_buildings": sum(1 for x in campus.buildings if x.get("has_indoor")),
        },
        "highlights": [place_summary(campus, nid) for nid in campus.highlight_ids],
        "start_points": [place_summary(campus, nid) for nid in campus.start_point_ids],
    })


@bp.get("/campus/logo")
def campus_logo():
    campus = get_request_campus()
    logo = campus.branding.get("logo")
    if not logo:
        raise ApiError("not_found", "This campus has no logo.", 404)
    return send_pack_file(campus.pack_dir, safe_relative_path(logo))


@bp.get("/campus/cover")
def campus_cover():
    campus = get_request_campus()
    cover = campus.branding.get("cover_image")
    if not cover:
        raise ApiError("not_found", "This campus has no cover image.", 404)
    return send_pack_file(campus.pack_dir, safe_relative_path(cover))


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
