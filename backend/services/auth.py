"""Users, password hashing, login lockout and permission decorators.

Permissions are always enforced here on the backend; hiding buttons on the frontend is cosmetic.
"""
import re
import threading
import time
from functools import wraps
from typing import Callable, Optional

from flask import current_app, g, session
from sqlalchemy import func, select
from werkzeug.security import check_password_hash, generate_password_hash

from api import ApiError
from db.models import User, UserSettings
from db.session import db_session

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


# ---------------------------------------------------------------- validation / creation

def validate_registration(username: str, email: str, password: str) -> None:
    if not USERNAME_RE.match(username):
        raise ApiError("invalid_username", "Username must be 3-32 letters, digits, '_', '.' or '-'.", 400)
    if len(email) > 255 or not EMAIL_RE.match(email):
        raise ApiError("invalid_email", "Please enter a valid email address.", 400)
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > 128:
        raise ApiError("weak_password", f"Password must be {MIN_PASSWORD_LENGTH}-128 characters.", 400)


def find_user(db, username: str) -> Optional[User]:
    return db.scalar(select(User).where(func.lower(User.username) == username.lower()))


def create_user(db, username: str, email: str, password: str, role: str = "user") -> User:
    """Create a user (callers decide the role; the register endpoint always passes 'user')."""
    validate_registration(username, email, password)
    if find_user(db, username) is not None:
        raise ApiError("username_taken", "That username is already taken.", 409)
    if db.scalar(select(User).where(func.lower(User.email) == email.lower())) is not None:
        raise ApiError("email_taken", "That email is already registered.", 409)
    user = User(
        username=username,
        email=email.lower(),
        # werkzeug: salted hash (scrypt by default); the plaintext is never stored
        password_hash=generate_password_hash(password),
        role=role,
    )
    db.add(user)
    db.flush()
    return user


def check_password(user: User, password: str) -> bool:
    return check_password_hash(user.password_hash, password)


def get_or_create_settings(db, user: User) -> UserSettings:
    settings = db.scalar(select(UserSettings).where(UserSettings.user_id == user.user_id))
    if settings is None:
        settings = UserSettings(user_id=user.user_id, theme="dark", language=None, accessible_default=False)
        db.add(settings)
        db.flush()
    return settings


# ---------------------------------------------------------------- lockout

class LoginLimiter:
    """In-memory failure counter keyed by (username, ip).

    After `max_failures` failures inside the window, that key is locked for `lockout_seconds`.
    Good enough for one Flask process; a multi-process deployment would move this to Redis/MySQL.
    """

    def __init__(self, max_failures: int = 5, lockout_seconds: int = 300):
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._locked_until: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(username: str, ip: str) -> tuple[str, str]:
        return (username.strip().lower(), ip or "?")

    def seconds_locked(self, username: str, ip: str) -> int:
        with self._lock:
            until = self._locked_until.get(self._key(username, ip), 0)
            return max(0, int(until - time.time() + 0.999))

    def record_failure(self, username: str, ip: str) -> None:
        key = self._key(username, ip)
        now = time.time()
        with self._lock:
            recent = [t for t in self._failures.get(key, []) if now - t < self.lockout_seconds]
            recent.append(now)
            self._failures[key] = recent
            if len(recent) >= self.max_failures:
                self._locked_until[key] = now + self.lockout_seconds
                self._failures[key] = []

    def reset(self, username: str, ip: str) -> None:
        key = self._key(username, ip)
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)


def get_limiter() -> LoginLimiter:
    return current_app.extensions["login_limiter"]


# ---------------------------------------------------------------- session helpers

def login_user(user: User) -> None:
    session.clear()  # new session on login (prevents session fixation)
    session["user_id"] = user.user_id
    session.permanent = False


def logout_user() -> None:
    session.clear()


def current_user() -> Optional[User]:
    """The logged-in user for this request, or None for guests (cached on flask.g)."""
    if "current_user" in g:
        return g.current_user
    user = None
    user_id = session.get("user_id")
    if isinstance(user_id, int):
        user = db_session().get(User, user_id)
        if user is None:
            session.clear()  # account deleted
    g.current_user = user
    return user


def login_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            raise ApiError("login_required", "Please log in first.", 401)
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            raise ApiError("login_required", "Please log in first.", 401)
        if user.role != "admin":
            raise ApiError("forbidden", "Administrator permission required.", 403)
        return fn(*args, **kwargs)

    return wrapper


def dev_or_admin_required(fn: Callable) -> Callable:
    """Development tools: open to everyone when DEV_MODE=1, otherwise admins only."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_app.config.get("DEV_MODE"):
            return fn(*args, **kwargs)
        return admin_required(fn)(*args, **kwargs)

    return wrapper


def user_json(user: User) -> dict:
    return {"user_id": user.user_id, "username": user.username, "role": user.role}
