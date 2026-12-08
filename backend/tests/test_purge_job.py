"""The nightly purge job's entry point, as the hosted scheduler runs it (T-404)."""

import json
import logging
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.jobs import purge
from app.models import User

pytestmark = pytest.mark.integration


@pytest.fixture
def restore_logging() -> Iterator[None]:
    """The job reconfigures the root logger; put it back for the tests that follow."""
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.mark.usefixtures("restore_logging")
def test_the_job_purges_due_accounts_and_logs_each_as_json(
    user_factory: Callable[..., User],
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    due, kept = user_factory(), user_factory()
    due.deletion_requested_at = datetime.now(UTC) - timedelta(days=31)
    kept.deletion_requested_at = datetime.now(UTC) - timedelta(days=29)
    db_session.flush()
    due_id, due_email = str(due.id), due.email
    monkeypatch.setattr(purge, "get_session_factory", lambda: lambda: nullcontext(db_session))

    purge.main()

    out, err = capsys.readouterr()
    assert "Purged 1 account(s)" in out
    records = [json.loads(line) for line in err.splitlines() if line.startswith("{")]
    purged = [record for record in records if record["message"] == "Account purged"]
    assert [record["user_id"] for record in purged] == [due_id]
    assert due_email not in err
