"""Flask entry point: loads every campus pack once, registers one blueprint per endpoint."""
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

import config
from services import campus_store
from api import ApiError
from api.campus import bp as campus_bp
from api.locate import bp as locate_bp
from api.destination import bp as destination_bp
from api.route import bp as route_bp
from api.speech import bp as speech_bp
from api.refs import bp as refs_bp
from api.dev import bp as dev_bp


def create_app(campuses_dir=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
    app.json.ensure_ascii = False  # return 中文 as-is instead of \uXXXX escapes
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Load all campus packs once at startup, never per request.
    packs = campus_store.load_all(campuses_dir or config.CAMPUSES_DIR)
    if config.CAMPUS_ID not in packs:
        raise RuntimeError(f"CAMPUS_ID={config.CAMPUS_ID!r} not found; available: {sorted(packs)}")

    for bp in (campus_bp, locate_bp, destination_bp, route_bp, speech_bp, refs_bp, dev_bp):
        app.register_blueprint(bp, url_prefix="/api")

    # Every error is JSON: {"error": "...", "code": "..."}
    @app.errorhandler(ApiError)
    def handle_api_error(e):
        return jsonify({"error": e.message, "code": e.code}), e.status

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        code = (e.name or "error").lower().replace(" ", "_")
        return jsonify({"error": e.description, "code": code}), e.code

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        app.logger.exception(e)
        return jsonify({"error": str(e), "code": "internal_error"}), 500

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=config.PORT, debug=True)
