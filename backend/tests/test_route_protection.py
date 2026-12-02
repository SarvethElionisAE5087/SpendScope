"""Every endpoint needs an access token unless it is on the public list (docs/SECURITY.md §3.5).

New endpoints are therefore protected by default: adding a public one means adding it here
on purpose.
"""

import re

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.integration

PUBLIC_ROUTES = {
    ("GET", "/health"),
    ("GET", "/api/v1/health/ready"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
}


def api_routes() -> set[tuple[str, str]]:
    """Every (method, full path) of the API, including routes of included routers.

    The interactive docs (/docs, /openapi.json) are plain Starlette routes and are left out;
    they are disabled in production (docs/SECURITY.md §8).
    """
    return {
        (method, context.path)
        for context in iter_route_contexts(app.routes)
        if isinstance(context.route, APIRoute) and context.path is not None
        for method in context.methods or ()
    }


def protected_routes() -> list[tuple[str, str]]:
    return sorted(api_routes() - PUBLIC_ROUTES)


def test_the_public_list_matches_real_routes() -> None:
    assert api_routes() >= PUBLIC_ROUTES


def test_there_are_protected_routes_to_check() -> None:
    assert ("POST", "/api/v1/auth/logout") in protected_routes()


@pytest.mark.parametrize(("method", "path"), protected_routes())
def test_route_rejects_requests_without_a_token(client: TestClient, method: str, path: str) -> None:
    concrete_path = re.sub(r"\{[^}]+\}", "00000000-0000-7000-8000-000000000000", path)

    response = client.request(method, concrete_path)

    assert response.status_code == 401, f"{method} {path} is not protected"
    assert response.json()["code"] == "not_authenticated"
