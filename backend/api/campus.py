from flask import Blueprint, jsonify, send_from_directory

import config

from api import ApiError, get_request_campus
from services import campus_store

bp = Blueprint("campus", __name__)


@bp.get("/campuses")
def list_campuses():
    return jsonify(campus_store.list_campuses(default_id=config.CAMPUS_ID))


@bp.get("/campus")
def get_campus():
    return jsonify(get_request_campus().full())


@bp.get("/campus/logo")
def get_logo():
    campus = get_request_campus()
    logo = campus.branding.get("logo")
    if not logo:
        raise ApiError(f"Campus {campus.id} has no logo", "no_logo", 404)
    return send_from_directory(campus.dir, logo)
