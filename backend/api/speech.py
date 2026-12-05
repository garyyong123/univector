"""POST /api/speech -- multipart `audio` -> {text, language}. MOCK: not implemented yet (501).

The voice module replaces the body with Whisper; the frontend falls back to typing when it gets 501.
"""
from flask import Blueprint

from api import ApiError

bp = Blueprint("speech", __name__)


@bp.post("/speech")
def speech():
    raise ApiError("speech_not_ready", "Speech recognition is not available yet; please type instead.", 501)
