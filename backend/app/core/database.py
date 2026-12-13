"""SQLAlchemy engine and per-request sessions.

Services own transaction boundaries (docs/ARCHITECTURE.md §4.1): this module never commits.
Anything a request leaves uncommitted is rolled back when its session closes.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def create_db_engine(url: str) -> Engine:
    return create_engine(
        url,
        # Replace connections that died while idle in the pool.
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": 5,
            # Store and return timestamps in UTC; the app converts to the user's time zone.
            "options": "-c timezone=UTC",
        },
    )


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings().database_url.get_secret_value())


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


SessionFactory = Callable[[], AbstractContextManager[Session]]


def get_task_session_factory() -> SessionFactory:
    """FastAPI dependency: sessions for work that runs after the response has been sent
    (background tasks), when the request's own session is already closed."""
    return get_session_factory()


def check_database(session: Session) -> None:
    """Raise sqlalchemy.exc.SQLAlchemyError if the database cannot answer a trivial query."""
    session.execute(text("SELECT 1"))
