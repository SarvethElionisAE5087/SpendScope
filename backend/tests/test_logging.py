import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.logging import (
    REDACTED,
    JsonFormatter,
    RedactingFilter,
    request_context_middleware,
    request_id_var,
)


def format_record(message: str, **extra: object) -> dict[str, object]:
    """Run a record through the redaction filter and JSON formatter, as the app does."""
    record = logging.makeLogRecord({"name": "test", "levelname": "INFO", "msg": message, **extra})
    RedactingFilter().filter(record)
    result: dict[str, object] = json.loads(JsonFormatter().format(record))
    return result


def test_records_are_json_with_the_current_request_id() -> None:
    token = request_id_var.set("req-12345678")
    try:
        payload = format_record("Request completed", path="/health", status_code=200)
    finally:
        request_id_var.reset(token)

    assert payload["message"] == "Request completed"
    assert payload["level"] == "INFO"
    assert payload["request_id"] == "req-12345678"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200


def test_sensitive_extra_fields_are_redacted() -> None:
    payload = format_record("Saved", amount="450.00", note="rent", password="x", merchant="Shop")

    for key in ("amount", "note", "password", "merchant"):
        assert payload[key] == REDACTED


def test_emails_and_bearer_tokens_are_masked_in_messages() -> None:
    payload = format_record("Login for asha@example.com with Authorization: Bearer abc.def.ghi")

    assert "asha@example.com" not in str(payload["message"])
    assert "abc.def.ghi" not in str(payload["message"])


def make_client() -> TestClient:
    app = FastAPI()
    app.middleware("http")(request_context_middleware)

    @app.get("/search")
    def search() -> dict[str, str]:
        return {"ok": "yes"}

    return TestClient(app)


def test_a_valid_incoming_request_id_is_kept() -> None:
    response = make_client().get("/search", headers={"X-Request-ID": "client-abc-12345"})

    assert response.headers["x-request-id"] == "client-abc-12345"


@pytest.mark.parametrize("incoming", ["", "short", "has spaces in it", "x" * 65])
def test_unusable_request_ids_are_replaced(incoming: str) -> None:
    response = make_client().get("/search", headers={"X-Request-ID": incoming})

    generated = response.headers["x-request-id"]
    assert generated != incoming
    assert len(generated) == 32


def test_request_log_has_the_path_but_not_the_query_string(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="app.request"):
        make_client().get("/search?q=salary-4500")

    record = next(r for r in caplog.records if r.getMessage() == "Request completed")
    assert record.__dict__["path"] == "/search"
    assert "salary-4500" not in json.dumps(record.__dict__, default=str)
