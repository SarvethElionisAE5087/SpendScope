"""Shared test fixtures.

Integration tests (marked `integration`) use the real PostgreSQL test database named by
TEST_DATABASE_URL (decision D-13). Migrations are applied once per test run, and every test
runs inside a transaction that is rolled back afterwards, even if the code under test commits.
"""

from collections.abc import Callable, Iterator
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from alembic import command
from app.core.database import create_db_engine, get_db, get_task_session_factory
from app.core.rate_limit import auth_rate_limits
from app.integrations import llm, ocr, storage
from app.integrations.storage import LocalFileStore
from app.main import app
from app.models import User
from tests.factories import make_user
from tests.llm_support import ScriptedLlmClient
from tests.ocr_support import FakeOcrProvider
from tests.receipt_support import Uploader
from tests.support import alembic_config, resolve_test_database_url, rollback_session


@pytest.fixture(autouse=True)
def _reset_rate_limits() -> Iterator[None]:
    """Rate-limit counts live in memory; start every test with none."""
    auth_rate_limits.reset()
    yield
    auth_rate_limits.reset()


@pytest.fixture(autouse=True)
def file_store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LocalFileStore:
    """Receipt images go to a folder of the test's own, never to backend/var/files."""
    store = LocalFileStore(tmp_path / "files")
    monkeypatch.setattr(storage, "get_file_store", lambda: store)
    return store


@pytest.fixture(autouse=True)
def ocr_provider(monkeypatch: pytest.MonkeyPatch) -> FakeOcrProvider:
    """No test runs Tesseract unless it asks to; set `.text` to what the image "says"."""
    provider = FakeOcrProvider()
    monkeypatch.setattr(ocr, "get_ocr_provider", lambda: provider)
    return provider


@pytest.fixture(autouse=True)
def llm_client(monkeypatch: pytest.MonkeyPatch) -> ScriptedLlmClient:
    """No test reaches an AI provider; queue answers with `.answer(...)` or `.fail()`."""
    client = ScriptedLlmClient()
    monkeypatch.setattr(llm, "get_llm_client", lambda: client)
    return client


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
def user_factory(db_session: Session) -> Callable[..., User]:
    """Create users in the test's session: `user_factory()` or `user_factory(email=...)`."""

    def create(**overrides: Any) -> User:
        return make_user(db_session, **overrides)

    return create


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """HTTP client for the app; requests use the test's rolled-back database session."""
    app.dependency_overrides[get_db] = lambda: db_session
    # Background tasks (reading receipts) use the same rolled-back session.
    app.dependency_overrides[get_task_session_factory] = lambda: lambda: nullcontext(db_session)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def uploader(client: TestClient, user_factory: Callable[..., User]) -> Uploader:
    """A signed-in user who uploads receipts (tests/receipt_support.py)."""
    return Uploader(client, user_factory())
