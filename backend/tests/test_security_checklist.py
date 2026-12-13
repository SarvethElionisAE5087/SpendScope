"""docs/SECURITY.md §11 checks that apply across every endpoint (T-403).

Self-checking where possible: new routes and fields are covered without editing this file.
Unauthenticated access is checked route by route in test_route_protection.py, and two-user
isolation in test_isolation.py and test_exports_and_deletion.py.
"""

import logging
import typing
import uuid
from decimal import Decimal
from typing import Annotated, Any

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel, TypeAdapter, ValidationError
from pydantic.fields import FieldInfo

from app.core.legal import CURRENT_AI_CONSENT_VERSION
from app.main import app
from app.schemas.common import MoneyInput, SignedMoneyInput
from tests.auth_support import STRONG_PASSWORD, register_payload
from tests.llm_support import ScriptedLlmClient

API = "/api/v1"


# --- Money values ---


def _mentions_decimal(annotation: Any) -> bool:
    return annotation is Decimal or any(_mentions_decimal(a) for a in typing.get_args(annotation))


def money_fields() -> list[tuple[str, str, FieldInfo]]:
    """(route, field, field info) for every Decimal in a request body or query string."""
    found = []
    for context in iter_route_contexts(app.routes):
        route = context.route
        if not isinstance(route, APIRoute) or context.path is None:
            continue
        model = route.body_field.field_info.annotation if route.body_field else None
        if isinstance(model, type) and issubclass(model, BaseModel):
            for name, info in model.model_fields.items():
                if _mentions_decimal(info.annotation):
                    found.append((context.path, name, info))
        for param in route.dependant.query_params:
            if _mentions_decimal(param.field_info.annotation):
                found.append((context.path, param.name, param.field_info))
    return found


def test_there_are_money_fields_to_check() -> None:
    assert len(money_fields()) >= 8


@pytest.mark.parametrize(
    "value",
    [12.5, 100, "12.505", "1e3", "NaN", "Infinity", "1000000000000.00", "", True, "12,50"],
)
@pytest.mark.parametrize(("route", "field", "info"), money_fields(), ids=lambda v: str(v))
def test_every_money_field_rejects_invalid_values(
    route: str, field: str, info: FieldInfo, value: Any
) -> None:
    """JSON numbers (floats), 3 decimals, exponents, NaN, huge values and junk: all rejected."""
    # An optional field keeps its constraints inside the annotation; others in metadata.
    field_type: Any = (
        Annotated[info.annotation, *info.metadata] if info.metadata else info.annotation
    )
    adapter: TypeAdapter[Any] = TypeAdapter(field_type)
    with pytest.raises(ValidationError):
        adapter.validate_python(value)


def test_positive_money_rejects_zero_and_negative_values() -> None:
    adapter: TypeAdapter[Decimal] = TypeAdapter(MoneyInput)
    for value in ["0", "0.00", "-1.00"]:
        with pytest.raises(ValidationError):
            adapter.validate_python(value)
    assert adapter.validate_python("1250.50") == Decimal("1250.50")


def test_signed_money_allows_withdrawals_but_not_zero() -> None:
    adapter: TypeAdapter[Decimal] = TypeAdapter(SignedMoneyInput)
    assert adapter.validate_python("-100.00") == Decimal("-100.00")
    with pytest.raises(ValidationError):
        adapter.validate_python("0.00")


# --- Logs ---


@pytest.mark.integration
def test_a_full_flow_logs_no_secrets_or_financial_details(
    client: TestClient, caplog: pytest.LogCaptureFixture, llm_client: ScriptedLlmClient
) -> None:
    caplog.set_level(logging.DEBUG)
    email = f"log-check-{uuid.uuid4().hex[:8]}@example.test"
    merchant, note, amount = "Zephyr Secret Shop", "very private note", "12345.67"
    question, answer = "Did I pay Quokka Dental?", "Yes, Quokka Dental got it."

    registered = client.post(f"{API}/auth/register", json=register_payload(email=email)).json()
    client.post(f"{API}/auth/login", json={"email": email, "password": "wrong-password-xyz"})
    tokens = registered["tokens"]
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    spend = {
        "type": "expense",
        "amount": amount,
        "occurred_on": "2026-11-02",
        "merchant": merchant,
        "note": note,
    }
    client.post(f"{API}/transactions", headers=headers, json=spend)
    client.post(f"{API}/transactions", headers=headers, json={**spend, "amount": 12.5})
    client.get(f"{API}/transactions/export.csv", headers=headers)
    client.post(
        f"{API}/assistant/consent",
        headers=headers,
        json={"enabled": True, "consent_version": CURRENT_AI_CONSENT_VERSION},
    )
    conversation = client.post(f"{API}/assistant/conversations", headers=headers).json()["id"]
    llm_client.answer(answer)
    asked = client.post(
        f"{API}/assistant/conversations/{conversation}/messages",
        headers=headers,
        json={"content": question},
    )
    assert asked.status_code == 201, asked.text
    client.post(f"{API}/users/me/export", headers=headers)
    client.post(f"{API}/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    client.request("DELETE", f"{API}/users/me", headers=headers, json={"password": "wrong-pw"})
    client.request("DELETE", f"{API}/users/me", headers=headers, json={"password": STRONG_PASSWORD})

    logged = "\n".join(f"{record.getMessage()} {record.__dict__}" for record in caplog.records)
    assert caplog.records, "the flow should have logged something"
    for secret in [
        STRONG_PASSWORD,
        "wrong-password-xyz",
        "wrong-pw",
        tokens["access_token"],
        tokens["refresh_token"],
        email,
        merchant,
        note,
        amount,
        "Quokka",  # in the question and in the answer
    ]:
        assert secret not in logged


# --- Rate limits ---


@pytest.mark.integration
def test_signed_in_requests_are_limited_per_account(client: TestClient) -> None:
    def signed_in() -> dict[str, str]:
        body = client.post(f"{API}/auth/register", json=register_payload()).json()
        return {"Authorization": f"Bearer {body['tokens']['access_token']}"}

    asha, ravi = signed_in(), signed_in()
    statuses = [client.get(f"{API}/users/me", headers=asha).status_code for _ in range(121)]

    assert statuses[:120] == [200] * 120
    assert statuses[120] == 429
    limited = client.get(f"{API}/users/me", headers=asha)
    assert int(limited.headers["retry-after"]) > 0
    assert client.get(f"{API}/users/me", headers=ravi).status_code == 200, "per account"
