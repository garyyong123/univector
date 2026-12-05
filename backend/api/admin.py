"""Admin console API (/api/admin/*). Every route here is @admin_required.

Prompt 9 adds: create universities / campuses, import packs, publish / unpublish, set default, rebuild CLIP index.
"""
from flask import Blueprint, jsonify
from sqlalchemy import func, select

from db.models import Building, Campus, Landmark, RouteNode, University
from db.session import db_session
from services.auth import admin_required

bp = Blueprint("admin", __name__)


def _count(db, model, campus_id: int) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.campus_id == campus_id)) or 0


@bp.get("/admin/campuses")
@admin_required
def admin_campuses():
    db = db_session()
    rows = db.execute(
        select(Campus, University.name).join(University, Campus.university_id == University.university_id).order_by(Campus.slug)
    ).all()
    return jsonify([
        {
            "slug": c.slug,
            "campus_name": c.campus_name,
            "university": uni_name,
            "name": c.branding.get("name"),
            "status": c.status,
            "default": c.is_default,
            "created_at": c.created_at.isoformat() + "Z",
            "counts": {
                "buildings": _count(db, Building, c.campus_id),
                "nodes": _count(db, RouteNode, c.campus_id),
                "landmarks": _count(db, Landmark, c.campus_id),
            },
        }
        for c, uni_name in rows
    ])
