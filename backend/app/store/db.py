"""Engine and session helpers. SQLite in WAL mode so SSE reruns and reads can overlap."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.store.models import Base

_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def init_db(url: str | None = None) -> Engine:
    """(Re)initialise the global engine. Tests pass an in-memory/temp URL."""
    global _engine, _factory
    url = url or get_settings().database_url
    if url.startswith("sqlite:///") and ":memory:" not in url:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _pragma(dbapi_conn, _rec):  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=10000")
            cur.close()

    Base.metadata.create_all(engine)
    _engine, _factory = engine, sessionmaker(engine, expire_on_commit=False)
    return engine


def dispose() -> None:
    """Close the pool and forget the engine so the database file can be replaced."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = _factory = None


def ensure_db() -> None:
    """Initialise once. Never replaces an engine that tests (or the CLI) already configured."""
    if _factory is None:
        init_db()


@contextmanager
def session_scope() -> Iterator[Session]:
    if _factory is None:
        init_db()
    assert _factory is not None
    s = _factory()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
