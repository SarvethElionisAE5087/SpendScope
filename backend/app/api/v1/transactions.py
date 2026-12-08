"""The signed-in user's transactions (T-204, docs/API_DOCUMENTATION.md §3.6, §3.7).

Another user's transaction ID answers 404, exactly like one that does not exist.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import StringConstraints

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.repositories.transaction_repository import TransactionFilters
from app.schemas.common import MoneyInput
from app.schemas.transactions import (
    TransactionCreate,
    TransactionPage,
    TransactionRead,
    TransactionType,
    TransactionUpdate,
)
from app.services import export_service, transaction_service

router = APIRouter(
    prefix="/transactions",
    tags=["transactions"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)

# A client-chosen key, such as a UUID, that makes a create request safe to retry.
IdempotencyKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,64}$")]
SearchText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


@router.get("/export.csv", response_class=Response)
def export_csv(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
) -> Response:
    """Transactions in a date range (inclusive; default this month) as CSV (T-401).

    UTF-8 with a byte order mark so Excel shows non-ASCII text correctly. Text that a
    spreadsheet would run as a formula is escaped (docs/SECURITY.md §7).
    """
    filename, text = export_service.transactions_csv(db, user, date_from, date_to)
    return Response(
        content="﻿" + text,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("")
def list_transactions(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    type: TransactionType | None = None,
    category_id: uuid.UUID | None = None,
    income_source_id: uuid.UUID | None = None,
    q: SearchText | None = None,
    min_amount: MoneyInput | None = None,
    max_amount: MoneyInput | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> TransactionPage:
    """Newest first, with totals over everything that matches the filters."""
    filters = TransactionFilters(
        date_from=date_from,
        date_to=date_to,
        type=type,
        category_id=category_id,
        income_source_id=income_source_id,
        text=q,
        min_amount=min_amount,
        max_amount=max_amount,
    )
    return transaction_service.list_transactions(db, user.id, filters, cursor=cursor, limit=limit)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    body: TransactionCreate,
    user: CurrentUser,
    db: DbSession,
    response: Response,
    idempotency_key: Annotated[IdempotencyKey | None, Header()] = None,
) -> TransactionRead:
    """Record income or an expense. Send an `Idempotency-Key` to make retries safe."""
    transaction = transaction_service.create_transaction(
        db, user, body.model_dump(), idempotency_key=idempotency_key
    )
    response.headers["Location"] = f"/api/v1/transactions/{transaction.id}"
    return transaction_service.to_read(db, user.id, [transaction])[0]


@router.get("/{transaction_id}")
def get_transaction(transaction_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TransactionRead:
    transaction = transaction_service.get_transaction(db, user.id, transaction_id)
    return transaction_service.to_read(db, user.id, [transaction])[0]


@router.patch("/{transaction_id}")
def update_transaction(
    transaction_id: uuid.UUID, body: TransactionUpdate, user: CurrentUser, db: DbSession
) -> TransactionRead:
    """Only the fields sent change; `null` clears an optional field."""
    transaction = transaction_service.update_transaction(
        db, user.id, transaction_id, body.model_dump(exclude_unset=True)
    )
    return transaction_service.to_read(db, user.id, [transaction])[0]


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    transaction_service.delete_transaction(db, user.id, transaction_id)
