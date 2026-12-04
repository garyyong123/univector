"""POST /api/destination: free-text destination -> node | category | clarify."""
from flask import Blueprint, jsonify, request

from api import error, get_request_campus
from services import llm

bp = Blueprint("destination", __name__)


@bp.post("/destination")
def destination():
    campus = get_request_campus()
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if not text:
        return error("Field 'text' is required", "missing_text")
    current = body.get("current_node")
    if current and not campus.has_node(current):
        return error(f"Unknown current_node: {current}", "unknown_node", 404)
    return jsonify(llm.parse_destination(campus, text, body.get("lang", "en"), current))
