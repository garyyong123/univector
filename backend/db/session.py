"""Database engine and session management.

- init_engine(url) builds one engine per process.
- db_session() returns the session for the current Flask request (closed at teardown).
- session_scope() is for scripts and tests: commit on success, roll back on error.
"""
from contextlib import contextmanager
from typing import Iterator, Optional

from flask import g, has_app_context
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_engine: Optional[Engine] = None
SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)


def make_engine(url: str) -> Engine:
    """Create an engine with settings that suit MySQL/MariaDB or SQLite."""
    if url.startswith("sqlite"):
        # In-memory SQLite needs one shared connection (StaticPool) so all sessions see the same DB.
        engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(engine, "connect")
        def _enable_fk(dbapi_conn, _record):  # SQLite enforces foreign keys only when asked
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

        return engine
    # pool_pre_ping avoids "MySQL server has gone away" after idle periods.
    return create_engine(url, pool_pre_ping=True, pool_recycle=3600)


def init_engine(url: str) -> Engine:
    global _engine
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    if _engine is not None:
        _engine.dispose()
    _engine = make_engine(url)
    SessionLocal.configure(bind=_engine)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Database engine not initialised; call init_engine() first.")
    return _engine


def db_session() -> Session:
    """Session bound to the current request (created lazily)."""
    if not has_app_context():
        raise RuntimeError("db_session() needs a Flask app context; use session_scope() in scripts.")
    if "db" not in g:
        g.db = SessionLocal()
    return g.db


def close_request_session(_exc=None) -> None:
    session = g.pop("db", None)
    if session is not None:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
