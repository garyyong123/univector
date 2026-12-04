"""GET /api/refs/<landmark_id>/<filename>: landmark reference screenshots of a campus pack."""
from flask import Blueprint, send_from_directory

from api import error, get_request_campus

bp = Blueprint("refs", __name__)


@bp.get("/refs/<landmark_id>/<path:filename>")
def get_ref(landmark_id, filename):
    campus = get_request_campus()
    if not campus.has_landmark(landmark_id):
        return error(f"Unknown landmark: {landmark_id}", "unknown_landmark", 404)
    # send_from_directory rejects path traversal and returns 404 for missing files.
    return send_from_directory(campus.refs_dir / landmark_id, filename)
