"""Default categories copied to every new user at registration (T-107, decision D-04)."""

import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category
from app.models.category import CATEGORY_KINDS
from app.services.category_service import DEFAULT_CATEGORIES_BY_KIND
from tests.auth_support import REGISTER_URL, register_payload

DATABASE_DOC = Path(__file__).resolve().parents[2] / "docs" / "DATABASE.md"


def documented_defaults() -> dict[str, list[str]]:
    """The default names listed in docs/DATABASE.md §4.6, by kind."""
    line = next(
        line
        for line in DATABASE_DOC.read_text(encoding="utf-8").splitlines()
        if line.startswith("Default set (")
    )
    expense, income = line.split("): ", 1)[1].removesuffix(".").split("; income: ")
    return {"expense": expense.split(", "), "income": income.split(", ")}


def categories_of(db_session: Session, user_id: uuid.UUID) -> list[Category]:
    return list(
        db_session.scalars(
            select(Category)
            .where(Category.user_id == user_id)
            .order_by(Category.kind, Category.sort_order)
        )
    )


def register(client: TestClient, **overrides: str) -> uuid.UUID:
    response = client.post(REGISTER_URL, json=register_payload(**overrides))
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["user"]["id"])


def test_the_code_matches_the_documented_default_set() -> None:
    documented = documented_defaults()

    assert len(documented["expense"]) == 18
    assert len(documented["income"]) == 7
    for kind in CATEGORY_KINDS:
        assert [default.name for default in DEFAULT_CATEGORIES_BY_KIND[kind]] == documented[kind]


@pytest.mark.parametrize("kind", CATEGORY_KINDS)
def test_default_icons_colours_and_names_are_well_formed(kind: str) -> None:
    defaults = DEFAULT_CATEGORIES_BY_KIND[kind]

    for default in defaults:
        assert re.fullmatch(r"[a-z][a-z0-9_]{0,39}", default.icon), default.icon
        assert re.fullmatch(r"#[0-9A-F]{6}", default.color), default.color
        assert 1 <= len(default.name) <= 60
    assert len({default.name.lower() for default in defaults}) == len(defaults)
    assert len({default.color for default in defaults}) == len(defaults)  # easy to tell apart
    assert defaults[-1].name == "Other"


@pytest.mark.integration
def test_registration_creates_the_default_categories(
    client: TestClient, db_session: Session
) -> None:
    user_id = register(client)

    categories = categories_of(db_session, user_id)

    by_kind = {
        kind: [category for category in categories if category.kind == kind]
        for kind in CATEGORY_KINDS
    }
    for kind, defaults in DEFAULT_CATEGORIES_BY_KIND.items():
        stored = by_kind[kind]
        assert [(c.name, c.icon, c.color) for c in stored] == [
            (d.name, d.icon, d.color) for d in defaults
        ]
        assert [c.sort_order for c in stored] == list(range(len(defaults)))
    for category in categories:
        assert category.is_default is True
        assert category.is_archived is False
        assert category.parent_id is None
        assert category.deleted_at is None
    assert len(categories) == 25


@pytest.mark.integration
def test_each_user_gets_their_own_copies(client: TestClient, db_session: Session) -> None:
    asha = register(client)
    ravi = register(client)

    asha_categories = categories_of(db_session, asha)
    ravi_categories = categories_of(db_session, ravi)

    assert len(asha_categories) == len(ravi_categories) == 25
    assert {c.id for c in asha_categories}.isdisjoint({c.id for c in ravi_categories})
    assert [c.name for c in asha_categories] == [c.name for c in ravi_categories]


@pytest.mark.integration
def test_a_rejected_registration_creates_no_categories(
    client: TestClient, db_session: Session
) -> None:
    register(client, email="asha@example.test")

    taken = client.post(REGISTER_URL, json=register_payload(email="ASHA@example.test"))
    weak = client.post(REGISTER_URL, json=register_payload(password="password123"))

    assert taken.status_code == 409
    assert weak.status_code == 422
    assert db_session.scalar(select(func.count()).select_from(Category)) == 25
