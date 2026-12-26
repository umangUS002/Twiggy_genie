"""SQLAlchemy 2.0 database engine and session factory (Neon Postgres + SQLite fallback)."""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine(url: str) -> Engine:
    is_sqlite = url.startswith("sqlite")
    kwargs: dict = {"future": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
    else:
        # Ideal settings for Neon serverless Postgres pooled connections:
        # pool_recycle=180 rotates before idle timeout without paying a SELECT 1 pre-ping on every click
        kwargs["pool_pre_ping"] = False
        kwargs["pool_recycle"] = 180
        kwargs["pool_size"] = 8
        kwargs["max_overflow"] = 12
    eng = create_engine(url, **kwargs)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


_settings = get_settings()
engine: Engine = _build_engine(_settings.sqlalchemy_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(target_engine: Engine | None = None) -> None:
    """Create all tables idempotently (safe for startup and test fixtures)."""
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=target_engine or engine)


def reconfigure_engine(url: str) -> Engine:
    """Allow test harnesses to point SessionLocal at an isolated database."""
    global engine
    engine = _build_engine(url)
    SessionLocal.configure(bind=engine)
    return engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Context manager for mutating MCP tools and background/CLI scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def readonly_session() -> Generator[Session, None, None]:
    """Lightweight read-only session (skips redundant COMMIT round-trip over remote Neon)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
