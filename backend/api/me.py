"""Logged-in user's own data: settings, favourites, recent searches / activity."""
from flask import Blueprint, jsonify
from sqlalchemy import select

from api import ApiError, get_request_campus, json_body
from db.models import Building, Facility, Favourite, RecentActivity, RecentSearch, RouteNode
from db.session import db_session
from services.auth import current_user, get_or_create_settings, login_required
from services.history import lookup_building_id, lookup_facility_id
from services.text import LANGS

bp = Blueprint("me", __name__)

THEMES = ("dark", "light")
RECENT_LIMIT = 20


def settings_json(s) -> dict:
    return {"theme": s.theme, "language": s.language, "accessible_default": s.accessible_default}


@bp.get("/me/settings")
@login_required
def get_settings():
    db = db_session()
    settings = get_or_create_settings(db, current_user())
    db.commit()
    return jsonify(settings_json(settings))


@bp.put("/me/settings")
@login_required
def put_settings():
    body = json_body()
    db = db_session()
    settings = get_or_create_settings(db, current_user())
    if "theme" in body:
        if body["theme"] not in THEMES:
            raise ApiError("bad_request", f"'theme' must be one of {list(THEMES)}.", 400)
        settings.theme = body["theme"]
    if "language" in body:
        if body["language"] is not None and body["language"] not in LANGS:
            raise ApiError("bad_request", f"'language' must be one of {list(LANGS)} or null.", 400)
        settings.language = body["language"]
    if "accessible_default" in body:
        if not isinstance(body["accessible_default"], bool):
            raise ApiError("bad_request", "'accessible_default' must be true or false.", 400)
        settings.accessible_default = body["accessible_default"]
    db.commit()
    return jsonify(settings_json(settings))


def _node_key(db, node_id: int) -> str | None:
    return db.scalar(select(RouteNode.node_key).where(RouteNode.node_id == node_id))


def favourite_json(db, fav: Favourite, campus) -> dict:
    building_code = fav.building.building_code if fav.building else None
    node_key = _node_key(db, fav.facility.node_id) if fav.facility else None
    if node_key:
        name = (campus.nodes.get(node_key) or {}).get("name")
    else:
        name = (campus.buildings_by_id.get(building_code) or {}).get("name")
    return {
        "favourite_id": fav.favourite_id,
        "campus": campus.slug,
        "type": "facility" if fav.facility_id else "building",
        "building": building_code,
        "node_id": node_key,
        "name": name,
    }


@bp.get("/me/favourites")
@login_required
def list_favourites():
    campus = get_request_campus()
    db = db_session()
    rows = db.scalars(
        select(Favourite)
        .where(Favourite.user_id == current_user().user_id, Favourite.campus_id == campus.campus_id)
        .order_by(Favourite.favourite_id.desc())
    ).all()
    return jsonify([favourite_json(db, f, campus) for f in rows])


@bp.post("/me/favourites")
@login_required
def add_favourite():
    campus = get_request_campus()
    body = json_body()
    db = db_session()
    user = current_user()
    building_id = facility_id = None
    if isinstance(body.get("node_id"), str):
        facility_id = lookup_facility_id(db, campus, body["node_id"])
        if facility_id is None:
            raise ApiError("unknown_node", "That place cannot be saved as a favourite.", 404)
        node = campus.nodes[body["node_id"]]
        building_id = lookup_building_id(db, campus, node.get("building"))
    elif isinstance(body.get("building"), str):
        building_id = lookup_building_id(db, campus, body["building"])
        if building_id is None:
            raise ApiError("unknown_building", f"Unknown building '{body['building']}'.", 404)
    else:
        raise ApiError("bad_request", "Give 'node_id' (a room or facility) or 'building'.", 400)

    existing = db.scalar(select(Favourite).where(
        Favourite.user_id == user.user_id,
        Favourite.campus_id == campus.campus_id,
        Favourite.building_id.is_(None) if building_id is None else Favourite.building_id == building_id,
        Favourite.facility_id.is_(None) if facility_id is None else Favourite.facility_id == facility_id,
    ))
    if existing is not None:
        return jsonify(favourite_json(db, existing, campus))
    fav = Favourite(user_id=user.user_id, campus_id=campus.campus_id, building_id=building_id, facility_id=facility_id)
    db.add(fav)
    db.commit()
    return jsonify(favourite_json(db, fav, campus)), 201


@bp.delete("/me/favourites/<int:favourite_id>")
@login_required
def delete_favourite(favourite_id: int):
    db = db_session()
    fav = db.get(Favourite, favourite_id)
    if fav is None or fav.user_id != current_user().user_id:
        raise ApiError("not_found", "Favourite not found.", 404)
    db.delete(fav)
    db.commit()
    return jsonify({"deleted": favourite_id})


@bp.get("/me/recent")
@login_required
def recent():
    campus = get_request_campus()
    db = db_session()
    user_id = current_user().user_id
    searches = db.scalars(
        select(RecentSearch)
        .where(RecentSearch.user_id == user_id, RecentSearch.campus_id == campus.campus_id)
        .order_by(RecentSearch.search_id.desc())
        .limit(RECENT_LIMIT)
    ).all()
    activity = db.scalars(
        select(RecentActivity)
        .where(RecentActivity.user_id == user_id, RecentActivity.campus_id == campus.campus_id)
        .order_by(RecentActivity.activity_id.desc())
        .limit(RECENT_LIMIT)
    ).all()

    def activity_json(a: RecentActivity) -> dict:
        building_code = db.scalar(select(Building.building_code).where(Building.building_id == a.building_id)) if a.building_id else None
        node_key = None
        if a.facility_id:
            fac = db.get(Facility, a.facility_id)
            node_key = _node_key(db, fac.node_id) if fac else None
        name = (campus.nodes.get(node_key) or {}).get("name") if node_key else (
            (campus.buildings_by_id.get(building_code) or {}).get("name")
        )
        return {"building": building_code, "node_id": node_key, "name": name, "created_at": a.created_at.isoformat() + "Z"}

    return jsonify({
        "searches": [{"query": s.search_query, "created_at": s.created_at.isoformat() + "Z"} for s in searches],
        "activity": [activity_json(a) for a in activity],
    })
