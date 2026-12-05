"""Authentication: register / login / logout / me (Flask session cookie)."""
from flask import Blueprint, current_app, jsonify, request

from api import ApiError, json_body
from db.session import db_session
from services.auth import (
    check_password,
    create_user,
    current_user,
    find_user,
    get_limiter,
    login_user,
    logout_user,
    user_json,
)

bp = Blueprint("auth", __name__)


def _str_field(body: dict, key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise ApiError("bad_request", f"'{key}' is required.", 400)
    return value


@bp.post("/auth/register")
def register():
    body = json_body()
    username = _str_field(body, "username").strip()
    email = _str_field(body, "email").strip()
    password = _str_field(body, "password")
    db = db_session()
    # The role is never taken from the request: self-registration always creates a normal user.
    user = create_user(db, username, email, password, role="user")
    db.commit()
    login_user(user)
    return jsonify(user_json(user)), 201


@bp.post("/auth/login")
def login():
    body = json_body()
    username = _str_field(body, "username").strip()
    password = _str_field(body, "password")
    ip = request.remote_addr or "?"
    limiter = get_limiter()

    wait = limiter.seconds_locked(username, ip)
    if wait > 0:
        raise ApiError("too_many_attempts", f"Too many failed logins. Try again in {wait} seconds.", 429)

    user = find_user(db_session(), username) if username else None
    if user is None or not check_password(user, password):
        limiter.record_failure(username, ip)
        current_app.logger.info("failed login for %r from %s", username, ip)
        raise ApiError("invalid_credentials", "Wrong username or password.", 401)

    limiter.reset(username, ip)
    login_user(user)
    return jsonify(user_json(user))


@bp.post("/auth/logout")
def logout():
    logout_user()
    return jsonify({"ok": True})


@bp.get("/auth/me")
def me():
    user = current_user()
    if user is None:
        raise ApiError("login_required", "Not logged in.", 401)
    return jsonify(user_json(user))
