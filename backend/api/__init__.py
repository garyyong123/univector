"""API blueprints, one per endpoint. Shared helpers live here."""
from flask import jsonify, request

import config
from services import campus_store


class ApiError(Exception):
    """Raise anywhere in a request; app.py turns it into {"error", "code"} JSON."""

    def __init__(self, message, code, status=400):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status


def error(message, code, status=400):
    """Contract error shape: {"error": "...", "code": "..."}."""
    return jsonify({"error": message, "code": code}), status


def get_request_campus():
    """The Campus for this request: ?campus=<id>, else config.CAMPUS_ID. Unknown id -> 404."""
    campus_id = request.args.get("campus") or config.CAMPUS_ID
    campus = campus_store.get_campus(campus_id)
    if campus is None:
        raise ApiError(f"Unknown campus: {campus_id}", "unknown_campus", 404)
    return campus
