"""The categories table: defaults, ownership and constraints (docs/DATABASE.md §3, §4.6)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, User
from app.utils.ids import new_id

pytestmark = pytest.mark.integration


def make_category(user: User, **overrides: object) -> Category:
    values: dict[str, object] = {"user_id": user.id, "kind": "expense", "name": "Pets", **overrides}
    return Category(**values)


def add(db_session: Session, *categories: Category) -> None:
    db_session.add_all(categories)
    db_session.flush()


def test_new_category_defaults(user_factory: Callable[..., User], db_session: Session) -> None:
    category = make_category(user_factory())
    add(db_session, category)

    assert category.id.version == 7
    assert category.is_default is False
    assert category.is_archived is False
    assert category.sort_order == 0
    assert category.parent_id is None
    assert category.icon is None
    assert category.color is None


@pytest.mark.parametrize("second_name", ["Pets", "pets", "PETS"])
def test_names_are_unique_per_user_and_kind_ignoring_case(
    user_factory: Callable[..., User], db_session: Session, second_name: str
) -> None:
    user = user_factory()
    add(db_session, make_category(user, name="Pets"))

    db_session.add(make_category(user, name=second_name))
    with pytest.raises(IntegrityError, match="categories_user_id_kind_name_uq"):
        db_session.flush()


def test_the_same_name_is_allowed_for_another_kind_or_another_user(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    other = user_factory()

    add(
        db_session,
        make_category(user, kind="expense", name="Gift"),
        make_category(user, kind="income", name="Gift"),
        make_category(other, kind="expense", name="Gift"),
    )


def test_a_deleted_category_frees_its_name(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    add(db_session, make_category(user, deleted_at=datetime.now(UTC)))

    add(db_session, make_category(user))


@pytest.mark.parametrize(
    ("values", "constraint"),
    [
        ({"kind": "transfer"}, "categories_kind_ck"),
        ({"color": "#4caf50"}, "categories_color_ck"),  # lower case: one spelling only
        ({"color": "#4CAF5Z"}, "categories_color_ck"),
        ({"color": "green  "}, "categories_color_ck"),
    ],
)
def test_category_check_constraints(
    user_factory: Callable[..., User],
    db_session: Session,
    values: dict[str, object],
    constraint: str,
) -> None:
    db_session.add(make_category(user_factory(), **values))

    with pytest.raises(IntegrityError, match=constraint):
        db_session.flush()


def test_a_sub_category_can_use_the_same_users_category_as_parent(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    parent = make_category(user, name="Food & Dining")
    add(db_session, parent)

    child = make_category(user, name="Street food", parent_id=parent.id)
    add(db_session, child)

    assert child.parent_id == parent.id


def test_a_parent_must_belong_to_the_same_user(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    someone_elses = make_category(user_factory(), name="Food & Dining")
    add(db_session, someone_elses)

    db_session.add(make_category(user_factory(), name="Street food", parent_id=someone_elses.id))
    with pytest.raises(IntegrityError, match="categories_user_id_parent_id_fk"):
        db_session.flush()


def test_a_category_cannot_be_its_own_parent(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    category_id = new_id()
    db_session.add(make_category(user_factory(), id=category_id, parent_id=category_id))

    with pytest.raises(IntegrityError, match="categories_not_own_parent_ck"):
        db_session.flush()


def test_categories_must_belong_to_an_existing_user(db_session: Session) -> None:
    db_session.add(Category(user_id=uuid.uuid4(), kind="expense", name="Pets"))

    with pytest.raises(IntegrityError, match="categories_user_id_fk"):
        db_session.flush()


def test_deleting_a_user_deletes_their_categories(
    user_factory: Callable[..., User], db_session: Session
) -> None:
    user = user_factory()
    other = user_factory()
    parent = make_category(user, name="Food & Dining")
    add(db_session, parent, make_category(other))
    add(db_session, make_category(user, name="Street food", parent_id=parent.id))

    db_session.delete(user)
    db_session.flush()
    db_session.expunge_all()

    assert db_session.scalars(select(Category.user_id)).all() == [other.id]
