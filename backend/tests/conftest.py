"""Test fixtures.

Database: TEST_DATABASE_URL if set (MySQL; its tables are dropped!), otherwise in-memory SQLite,
so the suite runs without MySQL. Each test gets fresh tables, demo-mini imported + published + default,
and a private copy of the campus packs (uploads never touch the real pack folders).
"""
import os
import shutil
from pathlib import Path

import pytest

from app import create_app
from config import Config
from db.models import Base
from db.session import SessionLocal, get_engine, session_scope
from services.auth import create_user
from services.campus_pack import import_pack
from services.campus_store import CampusStore, init_store

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEMO_PACK = BACKEND_DIR / "campuses" / "demo-mini"
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or Config.TEST_DATABASE_URL or "sqlite://"
PASSWORD = "correct-horse-42"


@pytest.fixture
def campuses_dir(tmp_path) -> Path:
    target = tmp_path / "campuses"
    shutil.copytree(DEMO_PACK, target / "demo-mini")
    return target


@pytest.fixture
def app(campuses_dir):
    app = create_app({
        "TESTING": True,
        "DATABASE_URL": TEST_DB_URL,
        "DEV_MODE": False,
        "CAMPUSES_DIR": campuses_dir,
        "SKIP_CAMPUS_LOAD": True,
    })
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session_scope() as s:
        import_pack(s, "demo-mini", campuses_dir / "demo-mini", publish=True, make_default=True)
    app.extensions["campus_store"] = init_store(CampusStore(SessionLocal, campuses_dir))
    yield app
    engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(username: str, role: str = "user", password: str = PASSWORD) -> None:
    with session_scope() as s:
        create_user(s, username, f"{username}@example.com", password, role=role)


def login(client, username: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"username": username, "password": password})


@pytest.fixture
def user_client(app):
    make_user("alice")
    c = app.test_client()
    assert login(c, "alice").status_code == 200
    return c


@pytest.fixture
def admin_client(app):
    make_user("root_admin", role="admin")
    c = app.test_client()
    assert login(c, "root_admin").status_code == 200
    return c
