"""POST /api/locate: photo (multipart image) or text description -> candidate nodes."""
from flask import Blueprint, jsonify, request

from api import error, get_request_campus
from services import locate_image, llm

bp = Blueprint("locate", __name__)


@bp.post("/locate")
def locate():
    campus = get_request_campus()
    if "image" in request.files:
        # Read into memory only; never written to disk.
        data = request.files["image"].read()
        if not data:
            return error("Empty image upload", "empty_image")
        return jsonify(locate_image.locate(campus, data))

    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if not text:
        return error("Send multipart 'image' or JSON {'text': ...}", "missing_input")
    return jsonify(llm.locate_from_text(campus, text, body.get("lang", "en")))
