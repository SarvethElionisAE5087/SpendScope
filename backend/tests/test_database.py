"""Checks on the test database itself and on the fixtures that isolate tests (T-007)."""

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from tests.support import alembic_config, rollback_session

pytestmark = pytest.mark.integration


def test_test_database_matches_the_project_setup(db_session: Session) -> None:
    row = db_session.execute(
        text(
            "SELECT current_database(), current_setting('server_version_num')::int, "
            "current_setting('server_encoding'), current_setting('TimeZone')"
        )
    ).one()
    database, version_num, encoding, time_zone = row

    assert database.endswith("_test")
    assert version_num >= 180000
    assert encoding == "UTF8"
    assert time_zone == "UTC"


def test_committed_work_is_rolled_back_after_a_test(db_engine: Engine) -> None:
    with rollback_session(db_engine) as session:
        session.execute(text("CREATE TABLE isolation_probe (id int)"))
        session.commit()  # becomes a savepoint release, not a real commit
        assert inspect(session.connection()).has_table("isolation_probe")

    with db_engine.connect() as connection:
        assert not inspect(connection).has_table("isolation_probe")


def test_models_and_migrations_are_in_sync(db_engine: Engine) -> None:
    """Fails when a model changes without a matching Alembic migration."""
    with db_engine.connect() as connection:
        command.check(alembic_config(connection))


def test_terms_migration_refuses_to_invent_consent_for_existing_users(db_engine: Engine) -> None:
    """Migration 0003 must fail, not backfill, when users exist without a consent record."""
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = alembic_config(connection)
            command.downgrade(config, "0002")
            connection.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, display_name) "
                    "VALUES (gen_random_uuid(), 'old@example.test', 'x', 'Old account')"
                )
            )
            with pytest.raises(IntegrityError, match="terms_version"):
                command.upgrade(config, "0003")
        finally:
            transaction.rollback()


def test_every_migration_can_be_reversed_and_reapplied(db_engine: Engine) -> None:
    """Runs all downgrades, then all upgrades, inside a transaction that is rolled back.

    PostgreSQL can roll back schema changes, so the test database is left untouched.
    """
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            config = alembic_config(connection)
            command.downgrade(config, "base")
            assert not inspect(connection).has_table("users")
            command.upgrade(config, "head")
            assert inspect(connection).has_table("users")
        finally:
            transaction.rollback()
