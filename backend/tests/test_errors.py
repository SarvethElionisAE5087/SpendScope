from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import (
    PROBLEM_CONTENT_TYPE,
    ConflictError,
    NotFoundError,
    register_exception_handlers,
)
from app.core.logging import request_context_middleware


class Item(BaseModel):
    amount: Decimal


def make_app() -> FastAPI:
    """A tiny app with the real middleware and error handlers."""
    app = FastAPI()
    app.middleware("http")(request_context_middleware)
    register_exception_handlers(app)

    @app.get("/missing")
    def missing() -> None:
        raise NotFoundError()

    @app.get("/duplicate")
    def duplicate() -> None:
        raise ConflictError("A budget already exists for this month.", code="duplicate_budget")

    @app.post("/items")
    def create_item(item: Item) -> dict[str, str]:
        return {"amount": str(item.amount)}

    @app.get("/crash")
    def crash() -> None:
        raise RuntimeError("database password is hunter2 for asha@example.com")

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(make_app(), raise_server_exceptions=False)


def test_domain_errors_become_problem_responses(client: TestClient) -> None:
    response = client.get("/missing")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM_CONTENT_TYPE
    body = response.json()
    assert body["type"] == "https://spendscope.app/problems/not-found"
    assert body["code"] == "not_found"
    assert body["status"] == 404
    assert body["request_id"] == response.headers["x-request-id"]


def test_errors_can_carry_a_specific_code(client: TestClient) -> None:
    response = client.get("/duplicate")

    assert response.status_code == 409
    assert response.json()["code"] == "duplicate_budget"
    assert response.json()["detail"] == "A budget already exists for this month."


def test_validation_errors_name_fields_without_echoing_input(client: TestClient) -> None:
    response = client.post("/items", json={"amount": "secret-value-123"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert [error["field"] for error in body["errors"]] == ["amount"]
    assert "secret-value-123" not in response.text


def test_unknown_routes_use_the_problem_format(client: TestClient) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM_CONTENT_TYPE
    assert response.json()["code"] == "not_found"


def test_wrong_method_keeps_the_allow_header(client: TestClient) -> None:
    response = client.delete("/missing")

    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"
    assert response.headers["allow"] == "GET"


def test_unexpected_errors_reveal_nothing_internal(client: TestClient) -> None:
    response = client.get("/crash")

    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    for leaked in ("hunter2", "asha@example.com", "RuntimeError", "Traceback"):
        assert leaked not in response.text
