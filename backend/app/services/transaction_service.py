"""The signed-in user's transactions (T-204, docs/API_DOCUMENTATION.md §3.6, §3.7).

The database guarantees ownership and the basic shape (T-203). This service adds the rules
that need other rows:
- An expense needs a category of kind expense; an income category is only for income.
- New references must be live: a deleted or archived category, or a deleted income source,
  cannot be chosen. A transaction that already uses a since-archived category can still be
  edited.
- The date is at most one year in the future.
- An `Idempotency-Key` makes creation safe to retry: the same key and body return the
  original transaction; the same key with a different body is a 409.
"""

import base64
import binascii
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.models import Category, IncomeSource, Transaction, User
from app.repositories import category_repository, income_source_repository, receipt_repository
from app.repositories import transaction_repository as repo
from app.repositories.transaction_repository import Position, TransactionFilters
from app.schemas.transactions import (
    CategorySummary,
    IncomeSourceSummary,
    TransactionPage,
    TransactionRead,
    TransactionTotals,
)
from app.services import user_service

_IDEMPOTENCY_INDEX = "transactions_user_id_idempotency_key_uq"
# Fields a request may set; everything else (currency, source, ...) is the server's.
EDITABLE_FIELDS = (
    "type",
    "amount",
    "occurred_on",
    "category_id",
    "income_source_id",
    "merchant",
    "note",
    "payment_method",
)


def _field_error(field: str, message: str) -> ValidationFailedError:
    return ValidationFailedError(message, errors=[{"field": field, "message": message}])


def _not_found() -> NotFoundError:
    return NotFoundError("Transaction not found.")


def _latest_allowed_date() -> date:
    today = datetime.now(UTC).date()
    try:
        return today.replace(year=today.year + 1)
    except ValueError:  # 29 February
        return today + timedelta(days=365)


@dataclass(frozen=True)
class _Values:
    """The fields a request decides, after merging an update into the current values."""

    type: str
    occurred_on: date
    category_id: uuid.UUID | None
    income_source_id: uuid.UUID | None


def _validate(
    db: Session,
    user_id: uuid.UUID,
    values: _Values,
    *,
    category_changed: bool,
    source_changed: bool,
    type_changed: bool,
) -> None:
    if values.occurred_on > _latest_allowed_date():
        raise _field_error("occurred_on", "The date can be at most one year in the future.")

    if values.type == "expense" and values.category_id is None:
        raise _field_error("category_id", "Choose a category for an expense.")
    if values.type != "income" and values.income_source_id is not None:
        raise _field_error("income_source_id", "Only income can come from an income source.")

    if values.category_id is not None and (category_changed or type_changed):
        category: Category | None
        if category_changed:
            # Choosing a category: it must be live and in use (not archived).
            category = category_repository.get(db, user_id, values.category_id)
            if category is None:
                raise _field_error("category_id", "Choose one of your categories.")
            if category.is_archived:
                raise _field_error("category_id", "This category is archived.")
        else:
            category = repo.categories_by_id(db, user_id, [values.category_id]).get(
                values.category_id
            )
        if category is not None and category.kind != values.type:
            raise _field_error(
                "category_id", f"Choose an {values.type} category for an {values.type}."
            )

    if (
        values.income_source_id is not None
        and source_changed
        and income_source_repository.get(db, user_id, values.income_source_id) is None
    ):
        raise _field_error("income_source_id", "Choose one of your income sources.")


def to_read(
    db: Session, user_id: uuid.UUID, transactions: list[Transaction]
) -> list[TransactionRead]:
    """Responses with each transaction's category, income source and receipt: three queries."""
    categories = repo.categories_by_id(
        db, user_id, [t.category_id for t in transactions if t.category_id is not None]
    )
    sources = repo.income_sources_by_id(
        db, user_id, [t.income_source_id for t in transactions if t.income_source_id is not None]
    )
    # The link is stored once, on the receipt (docs/DATABASE.md §4.12).
    receipts = receipt_repository.ids_by_transaction(db, user_id, [t.id for t in transactions])

    def category(t: Transaction) -> CategorySummary | None:
        found = categories.get(t.category_id) if t.category_id else None
        return (
            None
            if found is None
            else CategorySummary(id=found.id, name=found.name, icon=found.icon, color=found.color)
        )

    def source(t: Transaction) -> IncomeSourceSummary | None:
        found: IncomeSource | None = sources.get(t.income_source_id) if t.income_source_id else None
        return None if found is None else IncomeSourceSummary(id=found.id, name=found.name)

    return [
        TransactionRead(
            id=t.id,
            type=t.type,
            amount=t.amount,
            currency=t.currency,
            occurred_on=t.occurred_on,
            category=category(t),
            income_source=source(t),
            merchant=t.merchant,
            note=t.note,
            payment_method=t.payment_method,
            source=t.source,
            recurring_rule_id=t.recurring_rule_id,
            receipt_id=receipts.get(t.id),
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in transactions
    ]


def get_transaction(db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction:
    transaction = repo.get(db, user_id, transaction_id)
    if transaction is None:
        raise _not_found()
    return transaction


def _same_request(transaction: Transaction, fields: Mapping[str, object]) -> bool:
    """True if `fields` (a create request) would produce `transaction` again."""
    return all(getattr(transaction, name) == fields.get(name) for name in EDITABLE_FIELDS)


def _replay(db: Session, user: User, key: str, fields: Mapping[str, object]) -> Transaction:
    existing = repo.get_by_idempotency_key(db, user.id, key)
    if existing is None:  # pragma: no cover - only called after the key was found taken
        raise ConflictError("Please try again.", code="conflict")
    if existing.deleted_at is not None or not _same_request(existing, fields):
        raise ConflictError(
            "This Idempotency-Key was already used for a different transaction.",
            code="idempotency_key_reused",
        )
    return existing


def add_transaction(
    db: Session,
    user: User,
    fields: Mapping[str, object],
    *,
    source: str = "manual",
    idempotency_key: str | None = None,
) -> Transaction:
    """Validate and add a new transaction without committing, so a caller can change other
    rows in the same commit (confirming a receipt links it, T-509)."""
    values = _Values(
        type=str(fields["type"]),
        occurred_on=fields["occurred_on"],  # type: ignore[arg-type]
        category_id=fields.get("category_id"),  # type: ignore[arg-type]
        income_source_id=fields.get("income_source_id"),  # type: ignore[arg-type]
    )
    _validate(db, user.id, values, category_changed=True, source_changed=True, type_changed=True)

    currency = user_service.get_profile(db, user).base_currency
    transaction = Transaction(
        user_id=user.id,
        currency=currency,
        source=source,
        idempotency_key=idempotency_key,
        **{name: fields.get(name) for name in EDITABLE_FIELDS},
    )
    db.add(transaction)
    db.flush()
    return transaction


def create_transaction(
    db: Session, user: User, fields: Mapping[str, object], *, idempotency_key: str | None
) -> Transaction:
    """Create a transaction, or return the original one if the request is a retry."""
    if idempotency_key is not None and repo.get_by_idempotency_key(db, user.id, idempotency_key):
        return _replay(db, user, idempotency_key, fields)

    try:
        transaction = add_transaction(db, user, fields, idempotency_key=idempotency_key)
    except IntegrityError as exc:
        # Two retries arrived together and the other one won: answer like a retry.
        db.rollback()
        if idempotency_key is not None and _IDEMPOTENCY_INDEX in str(exc.orig):
            return _replay(db, user, idempotency_key, fields)
        raise
    db.commit()
    return transaction


def update_transaction(
    db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID, changes: Mapping[str, object]
) -> Transaction:
    """Apply the given fields; the resulting transaction must be valid as a whole."""
    unknown = set(changes) - set(EDITABLE_FIELDS)
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    transaction = get_transaction(db, user_id, transaction_id)

    def merged(name: str) -> object:
        return changes[name] if name in changes else getattr(transaction, name)

    values = _Values(
        type=str(merged("type")),
        occurred_on=merged("occurred_on"),  # type: ignore[arg-type]
        category_id=merged("category_id"),  # type: ignore[arg-type]
        income_source_id=merged("income_source_id"),  # type: ignore[arg-type]
    )
    _validate(
        db,
        user_id,
        values,
        category_changed="category_id" in changes
        and changes["category_id"] != transaction.category_id,
        source_changed="income_source_id" in changes
        and changes["income_source_id"] != transaction.income_source_id,
        type_changed="type" in changes and changes["type"] != transaction.type,
    )
    for name, value in changes.items():
        setattr(transaction, name, value)
    db.commit()
    return transaction


def delete_transaction(db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID) -> None:
    """Soft delete (docs/DATABASE.md §1); it no longer counts anywhere."""
    transaction = get_transaction(db, user_id, transaction_id)
    transaction.deleted_at = datetime.now(UTC)
    db.commit()


def encode_cursor(position: Position) -> str:
    raw = json.dumps({"d": position.occurred_on.isoformat(), "id": str(position.id)})
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> Position:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode()))
        return Position(occurred_on=date.fromisoformat(data["d"]), id=uuid.UUID(data["id"]))
    except (binascii.Error, ValueError, KeyError, TypeError) as exc:
        raise _field_error("cursor", "The cursor is not valid. Start again without it.") from exc


def list_transactions(
    db: Session,
    user_id: uuid.UUID,
    filters: TransactionFilters,
    *,
    cursor: str | None,
    limit: int,
) -> TransactionPage:
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise _field_error("from", "The start date must not be after the end date.")
    if filters.min_amount and filters.max_amount and filters.min_amount > filters.max_amount:
        raise _field_error("min_amount", "The minimum must not be above the maximum.")

    after = decode_cursor(cursor) if cursor is not None else None
    # One extra row tells whether another page follows.
    rows = repo.list_page(db, user_id, filters, after=after, limit=limit + 1)
    page, more = rows[:limit], len(rows) > limit
    next_cursor = (
        encode_cursor(Position(occurred_on=page[-1].occurred_on, id=page[-1].id)) if more else None
    )
    sums = repo.totals(db, user_id, filters)
    return TransactionPage(
        items=to_read(db, user_id, page),
        next_cursor=next_cursor,
        totals=TransactionTotals(
            income=sums.get("income", Decimal(0)), expense=sums.get("expense", Decimal(0))
        ),
    )
