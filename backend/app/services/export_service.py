"""CSV export of transactions (T-401) and the full personal data export (T-402).

docs/SECURITY.md §7: CSV cells that a spreadsheet would treat as a formula are escaped.
docs/SECURITY.md §8: the export holds the user's own data only, never password or token hashes.
"""

import csv
import io
import logging
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import Table
from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.models import User
from app.repositories import budget_repository
from app.repositories import export_repository as repo
from app.services import budget_service

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
    "date",
    "type",
    "amount",
    "currency",
    "category",
    "income_source",
    "merchant",
    "note",
    "payment_method",
    "source",
]
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")

# Never exported: secrets, and the owner ID that every row would repeat.
# storage_key is an internal file path; the images are served by GET /receipts/{id}/image.
EXCLUDED_COLUMNS = frozenset({"password_hash", "token_hash", "user_id", "storage_key"})
EXPORT_FORMAT = "spendscope-export"
EXPORT_VERSION = 1


def csv_text(value: str | None) -> str:
    """User-written text, made safe to open in a spreadsheet (formula injection)."""
    if not value:
        return ""
    return f"'{value}" if value.startswith(_FORMULA_START) else value


def transactions_csv(
    db: Session, user: User, date_from: date | None, date_to: date | None
) -> tuple[str, str]:
    """(file name, CSV) for the inclusive date range, defaulting to the current month."""
    month = budget_service.current_month(db, user)
    date_from = date_from or month
    date_to = date_to or date.fromordinal(budget_repository.next_month(month).toordinal() - 1)
    if date_from > date_to:
        message = "The start date must not be after the end date."
        raise ValidationFailedError(message, errors=[{"field": "from", "message": message}])

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    end = date.fromordinal(date_to.toordinal() + 1)
    for t, category, source in repo.transactions_with_names(db, user.id, date_from, end):
        writer.writerow(
            [
                t.occurred_on.isoformat(),
                t.type,
                f"{t.amount:.2f}",
                t.currency,
                csv_text(category),
                csv_text(source),
                csv_text(t.merchant),
                csv_text(t.note),
                t.payment_method or "",
                t.source,
            ]
        )
    logger.info("Transactions exported as CSV", extra={"user_id": str(user.id)})
    return f"spendscope-transactions-{date_from}_{date_to}.csv", out.getvalue()


def _plain(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value


def _rows(db: Session, user: User, table: Table) -> list[dict[str, Any]]:
    return [
        {key: _plain(value) for key, value in row.items() if key not in EXCLUDED_COLUMNS}
        for row in repo.rows(db, table, user.id)
    ]


def full_export(db: Session, user: User) -> tuple[str, dict[str, Any]]:
    """(file name, document): everything SpendScope holds about the user (DPDP Act 2023)."""
    now = datetime.now(UTC)
    document: dict[str, Any] = {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": now.isoformat(),
        "account": _rows(db, user, cast(Table, User.__table__))[0],
    }
    for table in repo.owned_tables():
        document[table.name] = _rows(db, user, table)
    logger.info("Personal data export downloaded", extra={"user_id": str(user.id)})
    return f"spendscope-export-{now:%Y-%m-%d}.json", document
