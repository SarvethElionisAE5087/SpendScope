"""The transactions table: constraints, same-owner references and indexes (T-203).

docs/DATABASE.md §3 (isolation) and §4.7 (table). The API arrives with T-204; these tests
show the database itself protects the data whatever the application does.
"""

import uuid
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, IncomeSource, Transaction, User
from app.models.transaction import PAYMENT_METHODS, TRANSACTION_SOURCES, TRANSACTION_TYPES

pytestmark = pytest.mark.integration


class Owner:
    """A user with one expense category, one income category and one income source."""

    def __init__(self, db: Session, user: User) -> None:
        self.user = user
        self.groceries = Category(user_id=user.id, kind="expense", name="Groceries")
        self.salary_category = Category(user_id=user.id, kind="income", name="Salary")
        self.day_job = IncomeSource(user_id=user.id, name="Day job", kind="salary")
        db.add_all([self.groceries, self.salary_category, self.day_job])
        db.flush()

    def expense(self, **overrides: Any) -> Transaction:
        values: dict[str, Any] = {
            "user_id": self.user.id,
            "type": "expense",
            "amount": Decimal("450.00"),
            "currency": "INR",
            "occurred_on": date(2026, 11, 29),
            "category_id": self.groceries.id,
            **overrides,
        }
        return Transaction(**values)

    def income(self, **overrides: Any) -> Transaction:
        values: dict[str, Any] = {
            "user_id": self.user.id,
            "type": "income",
            "amount": Decimal("45000.00"),
            "currency": "INR",
            "occurred_on": date(2026, 11, 28),
            "income_source_id": self.day_job.id,
            **overrides,
        }
        return Transaction(**values)


@pytest.fixture
def owner_factory(db_session: Session, user_factory: Callable[..., User]) -> Callable[[], Owner]:
    return lambda: Owner(db_session, user_factory())


def add(db: Session, *rows: Transaction) -> None:
    db.add_all(rows)
    db.flush()


def test_an_expense_is_stored_with_exact_amounts_and_defaults(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    owner = owner_factory()
    expense = owner.expense(amount=Decimal("1250.5"), merchant="Fresh Mart", payment_method="upi")
    add(db_session, expense)
    db_session.expire_all()

    stored = db_session.get(Transaction, expense.id)

    assert stored is not None
    assert stored.id.version == 7
    assert stored.amount == Decimal("1250.5000")  # NUMERIC(19,4), never a float
    assert isinstance(stored.amount, Decimal)
    assert stored.source == "manual"
    assert stored.deleted_at is None


def test_income_may_have_a_source_and_an_income_category(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    owner = owner_factory()

    add(
        db_session,
        owner.income(),
        owner.income(income_source_id=None),  # neither is required for income
        owner.income(category_id=owner.salary_category.id),
    )


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"amount": Decimal("0")}, "transactions_amount_ck"),
        ({"amount": Decimal("-10.00")}, "transactions_amount_ck"),
        ({"type": "transfer"}, "transactions_type_ck"),  # reserved for F-42
        ({"category_id": None}, "transactions_expense_category_ck"),
        ({"payment_method": "cheque"}, "transactions_payment_method_ck"),
        ({"source": "magic"}, "transactions_source_ck"),
    ],
)
def test_expense_check_constraints(
    db_session: Session,
    owner_factory: Callable[[], Owner],
    overrides: dict[str, Any],
    constraint: str,
) -> None:
    db_session.add(owner_factory().expense(**overrides))

    with pytest.raises(IntegrityError, match=constraint):
        db_session.flush()


def test_only_income_can_come_from_an_income_source(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    owner = owner_factory()
    db_session.add(owner.expense(income_source_id=owner.day_job.id))

    with pytest.raises(IntegrityError, match="transactions_income_source_ck"):
        db_session.flush()


def test_another_users_category_is_rejected_by_the_database(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    asha, ravi = owner_factory(), owner_factory()
    db_session.add(asha.expense(category_id=ravi.groceries.id))

    with pytest.raises(IntegrityError, match="transactions_user_id_category_id_fk"):
        db_session.flush()


def test_another_users_income_source_is_rejected_by_the_database(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    asha, ravi = owner_factory(), owner_factory()
    db_session.add(asha.income(income_source_id=ravi.day_job.id))

    with pytest.raises(IntegrityError, match="transactions_user_id_income_source_id_fk"):
        db_session.flush()


def test_an_unknown_category_is_rejected(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    db_session.add(owner_factory().expense(category_id=uuid.uuid4()))

    with pytest.raises(IntegrityError, match="transactions_user_id_category_id_fk"):
        db_session.flush()


def test_an_idempotency_key_is_used_once_per_user(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    asha, ravi = owner_factory(), owner_factory()
    # The same key for another user, and any number of transactions without a key, are fine.
    add(
        db_session,
        asha.expense(idempotency_key="key-1"),
        ravi.expense(idempotency_key="key-1"),
        asha.expense(),
        asha.expense(),
    )

    db_session.add(asha.expense(idempotency_key="key-1"))
    with pytest.raises(IntegrityError, match="transactions_user_id_idempotency_key_uq"):
        db_session.flush()


def test_a_recurring_occurrence_is_created_once(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    owner = owner_factory()
    rule_id = uuid.uuid4()  # the recurring_rules table arrives in Phase 2
    occurrence = {"recurring_rule_id": rule_id, "recurring_occurrence_on": date(2026, 12, 1)}
    add(db_session, owner.expense(source="recurring", **occurrence))

    db_session.add(owner.expense(source="recurring", **occurrence))
    with pytest.raises(
        IntegrityError, match="transactions_recurring_rule_id_recurring_occurrence_on_uq"
    ):
        db_session.flush()


def test_the_largest_mvp_amount_fits(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    expense = owner_factory().expense(amount=Decimal("999999999999.99"))
    add(db_session, expense)
    db_session.expire_all()

    stored = db_session.get(Transaction, expense.id)
    assert stored is not None
    assert stored.amount == Decimal("999999999999.99")


def test_a_category_with_transactions_cannot_be_removed_from_the_database(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    owner = owner_factory()
    add(db_session, owner.expense())

    db_session.delete(owner.groceries)
    with pytest.raises(IntegrityError, match="transactions_user_id_category_id_fk"):
        db_session.flush()


def test_deleting_a_user_deletes_their_transactions(
    db_session: Session, owner_factory: Callable[[], Owner]
) -> None:
    asha, ravi = owner_factory(), owner_factory()
    add(db_session, asha.expense(), asha.income(), ravi.expense())

    db_session.delete(asha.user)
    db_session.flush()
    db_session.expunge_all()

    assert db_session.scalars(select(Transaction.user_id).distinct()).all() == [ravi.user.id]
    assert db_session.scalar(select(func.count()).select_from(Category)) == 2  # Ravi's


def test_list_indexes_skip_deleted_rows_and_sort_newest_first(db_session: Session) -> None:
    rows = db_session.execute(
        text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'transactions'")
    )
    definitions: dict[str, str] = {row.indexname: row.indexdef for row in rows}

    listing = definitions["transactions_user_id_occurred_on_id_idx"]
    assert "occurred_on DESC" in listing
    for name in (
        "transactions_user_id_occurred_on_id_idx",
        "transactions_user_id_category_id_occurred_on_idx",
        "transactions_user_id_type_occurred_on_idx",
    ):
        assert "WHERE (deleted_at IS NULL)" in definitions[name], name


def test_the_choices_match_docs_database_md() -> None:
    assert TRANSACTION_TYPES == ("income", "expense")
    assert set(PAYMENT_METHODS) == {"cash", "card", "upi", "bank_transfer", "wallet", "other"}
    assert set(TRANSACTION_SOURCES) == {"manual", "receipt", "recurring", "import", "assistant"}
