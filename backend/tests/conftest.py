"""Shared test fixtures.

Integration tests (marked `integration`) use the real PostgreSQL test database named by
TEST_DATABASE_URL (decision D-13). Migrations are applied once per test run, and every test
runs inside a transaction that is rolled back afterwards, even if the code under test commits.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from alembic import command
from app.core.database import create_db_engine, get_db
from app.main import app
from tests.support import alembic_config, resolve_test_database_url, rollback_session


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    engine = create_db_engine(resolve_test_database_url())
    with engine.begin() as connection:
        command.upgrade(alembic_config(connection), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine: Engine) -> Iterator[Session]:
    with rollback_session(db_engine) as session:
        yield session


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """HTTP client for the app; requests use the test's rolled-back database session."""
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
