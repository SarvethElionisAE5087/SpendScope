"""Uploaded receipts and UPI payment screenshots (docs/DATABASE.md §4.12, T-508).

The image itself is in the FileStore under `storage_key`; this row holds what is known about
it. A receipt is linked to at most one transaction, through `transaction_id` only: the API's
`receipt_id` on a transaction is read from here, so the link is stored once.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.utils.ids import new_id

RECEIPT_KINDS = ("receipt", "upi_screenshot")
RECEIPT_STATUSES = ("pending", "processing", "processed", "failed", "confirmed")
# Images only for now (owner's decision, 2026-12-08); PDF bills come later.
RECEIPT_CONTENT_TYPES = ("image/jpeg", "image/png")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{value}'" for value in values) + ")"


class Receipt(TimestampMixin, Base):
    __tablename__ = "receipts"
    __table_args__ = (
        # The linked transaction must belong to the same user (docs/DATABASE.md §3).
        ForeignKeyConstraint(
            ["user_id", "transaction_id"], ["transactions.user_id", "transactions.id"]
        ),
        # One receipt per transaction.
        UniqueConstraint("transaction_id"),
        # The same file uploaded twice is the same receipt; this also makes retries safe.
        UniqueConstraint("user_id", "sha256"),
        CheckConstraint(_one_of("kind", RECEIPT_KINDS), name="kind"),
        CheckConstraint(_one_of("status", RECEIPT_STATUSES), name="status"),
        CheckConstraint(_one_of("content_type", RECEIPT_CONTENT_TYPES), name="content_type"),
        CheckConstraint("file_size_bytes > 0", name="file_size_bytes"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=new_id)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    transaction_id: Mapped[uuid.UUID | None]
    # Path in the FileStore; never a URL, never sent to clients.
    storage_key: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(50))
    # Size of the stored (cleaned) image.
    file_size_bytes: Mapped[int]
    # SHA-256 of the file as uploaded, to recognise the same file again.
    sha256: Mapped[str] = mapped_column(CHAR(64))
    kind: Mapped[str] = mapped_column(String(15), server_default="receipt")
    status: Mapped[str] = mapped_column(String(12), server_default="pending")
    ocr_provider: Mapped[str | None] = mapped_column(String(30))
    ocr_raw_text: Mapped[str | None] = mapped_column(Text)
    # Fields read from the image; amounts as strings (docs/DATABASE.md §4.12).
    extracted: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    failure_reason: Mapped[str | None] = mapped_column(String(200))
    processed_at: Mapped[datetime | None]
    # UTR of a UPI payment, for duplicate warnings (not unique: the user decides).
    upi_reference: Mapped[str | None] = mapped_column(String(35))


# The user's receipts, newest first.
Index("receipts_user_id_created_at_idx", Receipt.user_id, Receipt.created_at)
Index(
    "receipts_user_id_upi_reference_idx",
    Receipt.user_id,
    Receipt.upi_reference,
    postgresql_where=text("upi_reference IS NOT NULL"),
)
