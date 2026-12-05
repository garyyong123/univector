"""POST /api/destination -- free text -> a node, a category, or a clarifying question."""
from flask import Blueprint, jsonify

from api import ApiError, get_request_campus, json_body
from services.auth import current_user
from services.destination import resolve_destination
from services.history import record_search
from services.text import pick_lang

bp = Blueprint("destination", __name__)


@bp.post("/destination")
def destination():
    campus = get_request_campus()
    body = json_body()
    text = body.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        raise ApiError("bad_request", "'text' must be a non-empty string (max 500 characters).", 400)
    current_node = body.get("current_node")
    if current_node is not None and (not isinstance(current_node, str) or current_node not in campus.nodes):
        raise ApiError("unknown_node", f"Unknown current_node '{current_node}'.", 404)
    lang = pick_lang(body.get("lang"), campus)

    result = resolve_destination(campus, text.strip(), lang, current_node)
    record_search(current_user(), campus, text.strip())
    return jsonify(result)
