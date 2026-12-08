"""The client address used by the rate limits behind a proxy (T-404)."""

import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.api.v1.auth import client_ip
from tests.test_config import DB_URL, STRONG_SECRET, make_settings


def request(forwarded: str | None, peer: str = "10.0.0.5") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "headers": headers, "client": (peer, 1234)})


def test_without_a_proxy_the_header_is_ignored() -> None:
    assert client_ip(request("203.0.113.9"), trusted_proxy_hops=0) == "10.0.0.5"


def test_behind_one_proxy_the_address_it_appended_is_used() -> None:
    assert client_ip(request("203.0.113.9"), trusted_proxy_hops=1) == "203.0.113.9"


def test_addresses_a_client_adds_itself_are_never_trusted() -> None:
    # The client sent "X-Forwarded-For: 1.2.3.4"; the proxy appended the real address.
    spoofed = request("1.2.3.4, 203.0.113.9")

    assert client_ip(spoofed, trusted_proxy_hops=1) == "203.0.113.9"


def test_a_missing_header_falls_back_to_the_connection() -> None:
    assert client_ip(request(None), trusted_proxy_hops=1) == "10.0.0.5"


@pytest.mark.parametrize("url_end", ["", "?sslmode=disable", "?sslmode=prefer"])
def test_production_requires_an_encrypted_database_connection(url_end: str) -> None:
    with pytest.raises(ValidationError, match="TLS"):
        make_settings(
            environment="production",
            database_url=f"{DB_URL}{url_end}",
            jwt_secret=STRONG_SECRET,
        )


def test_production_accepts_a_tls_database_connection_behind_a_proxy() -> None:
    settings = make_settings(
        environment="production",
        database_url=f"{DB_URL}?sslmode=verify-full",
        jwt_secret=STRONG_SECRET,
        trusted_proxy_hops=1,
    )
    assert settings.trusted_proxy_hops == 1
