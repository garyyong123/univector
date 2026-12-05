"""POST /api/understand -- free text about a place -> a node, a category or a clarifying question.

{text, lang, role, current_node}:
  role="destination" (default): where the user wants to go; may answer type=category.
  role="start": where the user is now (picked by the user, never GPS); answers only type=node or type=clarify.
POST /api/destination is kept as an alias of role="destination".
"""
from flask import Blueprint, jsonify

from api import ApiError, get_request_campus, json_body
from services.auth import current_user
from services.history import record_search
from services.text import pick_lang
from services.understand import ROLES, understand as understand_text

bp = Blueprint("understand", __name__)


def _handle(fixed_role: str | None):
    campus = get_request_campus()
    body = json_body()
    text = body.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        raise ApiError("bad_request", "'text' must be a non-empty string (max 500 characters).", 400)
    role = fixed_role or body.get("role", "destination")
    if role not in ROLES:
        raise ApiError("bad_request", f"'role' must be one of {', '.join(ROLES)}.", 400)
    current_node = body.get("current_node")
    if current_node is not None and (not isinstance(current_node, str) or current_node not in campus.nodes):
        raise ApiError("unknown_node", f"Unknown current_node '{current_node}'.", 404)
    lang = pick_lang(body.get("lang"), campus)

    result = understand_text(campus, text.strip(), lang, role, current_node)
    if role == "destination":
        record_search(current_user(), campus, text.strip())
    return jsonify(result)


@bp.post("/understand")
def understand():
    return _handle(None)


@bp.post("/destination")
def destination():
    """Old path, same as /api/understand with role="destination"."""
    return _handle("destination")
