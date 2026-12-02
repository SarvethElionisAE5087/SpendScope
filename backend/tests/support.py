"""Helpers shared by test fixtures and database tests."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Connection, Engine, make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config(connection: Connection) -> Config:
    """Alembic config that runs on the given connection and leaves logging alone."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["connection"] = connection
    config.attributes["configure_logger"] = False
    return config


def resolve_test_database_url() -> str:
    """The test database URL, refusing anything that could be the development database."""
    settings = get_settings()
    if settings.test_database_url is None:
        pytest.skip("TEST_DATABASE_URL is not set")
    url = settings.test_database_url.get_secret_value()
    database = make_url(url).database or ""
    if not database.endswith("_test") or url == settings.database_url.get_secret_value():
        pytest.fail("TEST_DATABASE_URL must name a separate database ending in '_test'")
    return url


@contextmanager
def rollback_session(engine: Engine) -> Iterator[Session]:
    """A session inside an outer transaction that is always rolled back.

    `create_savepoint` turns the session's own commits into savepoints, so code under test
    can call `session.commit()` without anything reaching the database permanently.
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
