"""Response bodies for /api/v1/receipts (T-508, docs/API_DOCUMENTATION.md §3.12).

Never included: the owner's ID, the storage key, the file hash and the raw OCR text.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

ReceiptKind = Literal["receipt", "upi_screenshot"]


class ReceiptRead(BaseModel):
    id: uuid.UUID
    kind: ReceiptKind
    status: Literal["pending", "processing", "processed", "failed", "confirmed"]
    content_type: Literal["image/jpeg", "image/png"]
    file_size_bytes: int
    # Fields read from the image once processed; amounts are decimal strings.
    extracted: dict[str, Any] | None
    failure_reason: str | None
    transaction_id: uuid.UUID | None
    created_at: datetime
    processed_at: datetime | None


class ReceiptUploaded(ReceiptRead):
    # True when this exact file was uploaded before: the existing receipt is returned and no
    # new one is created, so a retried upload cannot make a duplicate.
    duplicate: bool


class ReceiptList(BaseModel):
    items: list[ReceiptRead]
