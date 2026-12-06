"""Flask server entry point: `python backend/app.py` (development) or create_app() for WSGI/tests."""
import sys
from pathlib import Path
from typing import Optional

# Allow `python backend/app.py` from the repo root: backend/ holds the top-level packages.
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from flask import Flask, abort, jsonify, send_from_directory  # noqa: E402

from api import register_api  # noqa: E402
from config import Config  # noqa: E402
from db.session import SessionLocal, close_request_session, init_engine  # noqa: E402
from services.auth import LoginLimiter  # noqa: E402
from services.campus_store import CampusStore, init_store  # noqa: E402


def create_app(overrides: Optional[dict] = None) -> Flask:
    """Application factory. `overrides` lets tests swap the database URL, DEV_MODE, etc."""
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    app.json.ensure_ascii = False  # send Chinese as UTF-8, not \u escapes
    app.json.sort_keys = False

    init_engine(app.config["DATABASE_URL"])
    app.teardown_appcontext(close_request_session)

    app.extensions["login_limiter"] = LoginLimiter(
        app.config["LOGIN_MAX_FAILURES"], app.config["LOGIN_LOCKOUT_SECONDS"]
    )
    if not app.config.get("SKIP_CAMPUS_LOAD"):
        app.extensions["campus_store"] = init_store(CampusStore(SessionLocal, app.config["CAMPUSES_DIR"]))

    register_api(app)
    register_frontend(app)
    return app


# Pages of the Vite multi-page build (frontend/vite.config.js).
FRONTEND_PAGES = ("index.html", "campus.html", "map.html", "admin.html")


def register_frontend(app: Flask) -> None:
    """Serve the built frontend (frontend/dist) when it exists; in development Vite serves it instead.

    Only explicit routes are used (no catch-all), so unknown /api URLs keep their JSON 404 / 405 errors.
    """

    def dist() -> Path:
        return Path(app.config["FRONTEND_DIST"])

    @app.get("/")
    def index():
        if (dist() / "index.html").is_file():
            return send_from_directory(dist(), "index.html")
        return jsonify({"service": "UniVector API", "health": "/api/health"})

    @app.get("/<page>.html")
    def page(page: str):
        name = f"{page}.html"
        if name not in FRONTEND_PAGES or not (dist() / name).is_file():
            abort(404)
        return send_from_directory(dist(), name)

    @app.get("/assets/<path:filename>")
    def assets(filename: str):
        # send_from_directory rejects paths that leave the folder
        return send_from_directory(dist() / "assets", filename, max_age=31536000)

    @app.get("/logo.png")
    def brand_logo():
        if not (dist() / "logo.png").is_file():
            abort(404)
        return send_from_directory(dist(), "logo.png", max_age=3600)


if __name__ == "__main__":
    application = create_app()
    # Debug reloader only in development; Vite proxies /api here (localhost:5000).
    application.run(host="127.0.0.1", port=5000, debug=not application.config["PRODUCTION"])
