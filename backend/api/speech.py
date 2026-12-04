"""POST /api/speech: multipart audio -> transcribed text."""
from flask import Blueprint, jsonify, request

from api import error, get_request_campus
from services import speech

bp = Blueprint("speech", __name__)


@bp.post("/speech")
def transcribe():
    campus = get_request_campus()  # validates ?campus=; languages come from its branding
    f = request.files.get("audio")
    if f is None:
        return error("multipart field 'audio' is required", "missing_audio")
    data = f.read()  # memory only
    if not data:
        return error("Empty audio upload", "empty_audio")
    return jsonify(speech.transcribe(campus, data, f.mimetype))
