"""POST /api/route: from node -> to node (or nearest of a category)."""
from flask import Blueprint, jsonify, request

from api import error, get_request_campus
from services import routing

bp = Blueprint("route", __name__)


@bp.post("/route")
def route():
    campus = get_request_campus()
    body = request.get_json(silent=True) or {}
    src, dst, cat = body.get("from"), body.get("to"), body.get("to_category")
    if not src or not (dst or cat):
        return error("'from' and one of 'to' / 'to_category' are required", "missing_fields")
    for node_id in (src, dst):
        if node_id and not campus.has_node(node_id):
            return error(f"Unknown node: {node_id}", "unknown_node", 404)
    if cat and not campus.nodes_by_category(cat):
        return error(f"Unknown category: {cat}", "unknown_category", 404)

    result = routing.find_route(campus, src, dst, cat, bool(body.get("accessible")), body.get("lang", "en"))
    if result is None:
        return error("No route found", "no_route", 404)
    return jsonify(result)
