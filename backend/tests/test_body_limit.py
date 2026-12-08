"""Request body size limits (docs/SECURITY.md §8): 1 MiB in general, 10 MiB for uploads."""

from collections.abc import Iterator
from typing import Any

from fastapi.testclient import TestClient

from app.core.body_limit import MAX_BODY_BYTES, MAX_UPLOAD_BODY_BYTES, body_limit
from app.main import app

LOGIN = "/api/v1/auth/login"
JSON = {"Content-Type": "application/json"}


def assert_refused(response: Any) -> None:
    assert response.status_code == 413
    body = response.json()
    assert body["code"] == "file_too_large"
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_only_the_upload_route_accepts_large_bodies() -> None:
    assert body_limit("/api/v1/receipts") == MAX_UPLOAD_BODY_BYTES
    assert body_limit(LOGIN) == MAX_BODY_BYTES
    assert body_limit("/api/v1/receipts/abc") == MAX_BODY_BYTES


def test_a_declared_length_over_the_limit_is_refused_before_reading() -> None:
    with TestClient(app) as client:
        response = client.post(LOGIN, content=b" " * (MAX_BODY_BYTES + 1), headers=JSON)

    assert_refused(response)


def test_a_body_without_a_length_is_counted_as_it_arrives() -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(3):
            yield b" " * (MAX_BODY_BYTES // 2)

    with TestClient(app) as client:
        response = client.post(LOGIN, content=chunks(), headers=JSON)

    assert "content-length" not in response.request.headers
    assert_refused(response)
