"""REST API under /api.

Shared helpers live here: ApiError (the one error format), the campus resolver and JSON parsing.
Blueprints are imported inside register_api() so services can import ApiError without import cycles.
"""
from typing import Any, Optional
from urllib.parse import quote

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Raise anywhere in a request: becomes {"error": {"code", "message"}} with `status`."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def error_response(code: str, message: str, status: int):
    return jsonify({"error": {"code": code, "message": message}}), status


def json_body() -> dict[str, Any]:
    """The request's JSON object, or a 400 bad_request."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("bad_request", "Request body must be a JSON object.", 400)
    return data


def get_request_campus():
    """Resolve ?campus=<slug> (or the default campus) to a Campus object; unknown -> 404 unknown_campus.

    Admins may also address draft / archived campuses.
    """
    from services import campus_store
    from services.auth import current_user

    slug = (request.args.get("campus") or "").strip() or campus_store.default_slug()
    if not slug:
        raise ApiError("unknown_campus", "No published campus is available.", 404)
    campus = campus_store.get_campus(slug)
    if campus is None:
        user = current_user()
        if user is not None and user.role == "admin":
            campus = campus_store.get_store().load_unpublished(slug)
    if campus is None:
        raise ApiError("unknown_campus", f"Unknown campus '{slug}'.", 404)
    return campus


def campus_file_url(campus, kind: str, path: Optional[str] = None) -> str:
    """URL for a campus file. Always carries ?campus= because <img src> bypasses src/api.js."""
    q = f"?campus={quote(campus.slug)}"
    if kind == "logo":
        return f"/api/campus/logo{q}"
    if kind == "cover":
        return f"/api/campus/cover{q}"
    if kind == "model":
        return f"/api/campus/models/{quote(path or '')}{q}"
    return f"/api/campus/images/{quote(path or '')}{q}"


def register_api(app: Flask) -> None:
    from api import admin, auth, campus, dev, me, route, speech, understand

    for module in (campus, understand, route, speech, auth, me, dev, admin):
        app.register_blueprint(module.bp, url_prefix="/api")

    @app.errorhandler(ApiError)
    def _api_error(exc: ApiError):
        return error_response(exc.code, exc.message, exc.status)

    @app.errorhandler(HTTPException)
    def _http_error(exc: HTTPException):
        # Keep the {"error": {...}} format for every /api URL (404, 405, 413, ...).
        codes = {404: "not_found", 405: "method_not_allowed", 413: "payload_too_large"}
        if request.path.startswith("/api"):
            return error_response(codes.get(exc.code, "http_error"), exc.description or exc.name, exc.code or 500)
        return exc

    @app.errorhandler(Exception)
    def _unexpected(exc: Exception):
        app.logger.exception("Unhandled error")
        return error_response("internal_error", "Internal server error.", 500)
