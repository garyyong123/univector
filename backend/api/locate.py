"""POST /api/locate -- photo (multipart `image`) or text ({text, lang}) -> candidate locations."""
from flask import Blueprint, jsonify, request

from api import ApiError, get_request_campus, json_body
from api.uploads import read_image
from services import locate as locate_service
from services.text import pick_lang

bp = Blueprint("locate", __name__)


@bp.post("/locate")
def locate():
    campus = get_request_campus()
    if request.files:
        data, _kind = read_image(request.files.get("image"))
        return jsonify(locate_service.locate_image(campus, data))

    body = json_body()
    text = body.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > 500:
        raise ApiError("bad_request", "'text' must be a non-empty string (max 500 characters).", 400)
    lang = pick_lang(body.get("lang"), campus)
    return jsonify(locate_service.locate_text(campus, text.strip(), lang))
