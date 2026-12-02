from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.main import app


@pytest.mark.integration
def test_ready_when_the_database_answers(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}


def test_not_ready_when_the_database_is_unreachable() -> None:
    # Nothing listens on port 1. Windows retries refused connections until the connect
    # timeout, so use a 1 s timeout here instead of the app's 5 s.
    engine = create_engine(
        "postgresql+psycopg://nobody:wrong-password@127.0.0.1:1/none",
        connect_args={"connect_timeout": 1},
    )

    def unreachable_db() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = unreachable_db
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()
        engine.dispose()

    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
    assert "wrong-password" not in response.text
    assert "nobody" not in response.text


def test_liveness_does_not_need_the_database() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
