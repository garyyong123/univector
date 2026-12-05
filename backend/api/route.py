"""POST /api/route -- {from, to | to_category, accessible, lang} -> route with segments and steps."""
from flask import Blueprint, jsonify

from api import ApiError, get_request_campus, json_body
from services.auth import current_user
from services.history import record_activity
from services.routing import plan_route
from services.text import pick_lang

bp = Blueprint("route", __name__)


@bp.post("/route")
def route():
    campus = get_request_campus()
    body = json_body()
    start = body.get("from")
    to = body.get("to")
    to_category = body.get("to_category")
    accessible = body.get("accessible", False)

    if not isinstance(start, str) or not start:
        raise ApiError("bad_request", "'from' must be a node id.", 400)
    if (to is None) == (to_category is None):
        raise ApiError("bad_request", "Give exactly one of 'to' or 'to_category'.", 400)
    if to is not None and (not isinstance(to, str) or not to):
        raise ApiError("bad_request", "'to' must be a node id.", 400)
    if to_category is not None and (not isinstance(to_category, str) or not to_category):
        raise ApiError("bad_request", "'to_category' must be a string.", 400)
    if not isinstance(accessible, bool):
        raise ApiError("bad_request", "'accessible' must be true or false.", 400)
    lang = pick_lang(body.get("lang"), campus)

    result = plan_route(campus, start, to, to_category, accessible, lang)
    record_activity(current_user(), campus, result["to"])
    return jsonify(result)
