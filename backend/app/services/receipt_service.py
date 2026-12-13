"""Receipts and UPI screenshots: upload (T-508), reading (T-509, T-519), confirming (T-521).

- The image is re-encoded without metadata before it is stored (app/utils/images.py).
- The same file uploaded again returns the existing receipt, so retries never duplicate.
- After the upload the image is read in the background: pending -> processing -> processed
  (or failed). Phone numbers and UPI IDs are masked before any text is stored.
- Confirming creates the transaction (`source = "receipt"`) and links the receipt to it in
  one commit. Nothing is saved as a transaction without that confirmation.
- Images are deleted with their receipt, with an erased transaction, and with the account.
"""

import hashlib
import logging
import uuid
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import SessionFactory
from app.core.errors import (
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
    ValidationFailedError,
)
from app.integrations import ocr, storage
from app.integrations.ocr import OcrUnavailableError
from app.integrations.storage import FileStore
from app.models import Receipt, Transaction, User
from app.repositories import receipt_repository as repo
from app.repositories import user_repository
from app.schemas.receipts import ReceiptKind, ReceiptRead
from app.services import receipt_parsing, transaction_service, user_service
from app.utils.ids import new_id
from app.utils.images import ImageRejectedError, clean_image

logger = logging.getLogger(__name__)

# Shown to the user (failure_reason); never technical details.
OCR_UNAVAILABLE = "The receipt could not be read automatically. Enter the details yourself."
OCR_ERROR = "Something went wrong while reading the receipt. Try again or enter the details."


def to_read(receipt: Receipt) -> ReceiptRead:
    return ReceiptRead.model_validate(receipt, from_attributes=True)


def upload(db: Session, user_id: uuid.UUID, data: bytes, kind: ReceiptKind) -> tuple[Receipt, bool]:
    """Store a new receipt, or return the existing one for the same file (`True`)."""
    sha256 = hashlib.sha256(data).hexdigest()
    existing = repo.get_by_sha256(db, user_id, sha256)
    if existing is not None:
        return existing, True
    try:
        image = clean_image(data)
    except ImageRejectedError as exc:
        if exc.code == "file_too_large":
            raise PayloadTooLargeError(exc.message) from exc
        raise ValidationFailedError(
            exc.message, code=exc.code, errors=[{"field": "file", "message": exc.message}]
        ) from exc

    receipt_id = new_id()
    key = f"receipts/{user_id}/{receipt_id}.{image.extension}"
    store = storage.get_file_store()
    store.save(key, image.data)
    receipt = Receipt(
        id=receipt_id,
        user_id=user_id,
        storage_key=key,
        content_type=image.content_type,
        file_size_bytes=len(image.data),
        sha256=sha256,
        kind=kind,
        status="pending",
    )
    db.add(receipt)
    try:
        db.commit()
    except IntegrityError:
        # The same file arrived twice at once, and the other request saved it first.
        db.rollback()
        store.delete(key)
        existing = repo.get_by_sha256(db, user_id, sha256)
        if existing is None:
            raise
        return existing, True
    except BaseException:
        store.delete(key)
        raise
    logger.info("Receipt uploaded", extra={"receipt_id": str(receipt.id)})
    return receipt, False


def get_receipt(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> Receipt:
    receipt = repo.get(db, user_id, receipt_id)
    if receipt is None:
        raise NotFoundError("Receipt not found.")
    return receipt


def list_receipts(db: Session, user_id: uuid.UUID, limit: int) -> list[ReceiptRead]:
    return [to_read(receipt) for receipt in repo.list_for_user(db, user_id, limit)]


def read_image(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> tuple[bytes, str]:
    receipt = get_receipt(db, user_id, receipt_id)
    try:
        return storage.get_file_store().read(receipt.storage_key), receipt.content_type
    except FileNotFoundError as exc:
        logger.error("Receipt image missing", extra={"receipt_id": str(receipt.id)})
        raise NotFoundError("The receipt image was not found.") from exc


def delete_receipt(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> None:
    """Delete the receipt and its image at once. A linked transaction stays, without it."""
    receipt = get_receipt(db, user_id, receipt_id)
    key = receipt.storage_key
    db.delete(receipt)
    db.commit()
    delete_files([key])


def _today(db: Session, user: User) -> datetime:
    zone = ZoneInfo(user_service.get_profile(db, user).time_zone)
    return datetime.now(UTC).astimezone(zone)


def process(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> None:
    """Read the receipt's image and store the suggested fields (or why it failed)."""
    receipt = repo.get(db, user_id, receipt_id)
    user = user_repository.get_by_id(db, user_id)
    if receipt is None or user is None or receipt.status == "confirmed":
        return
    receipt.status = "processing"
    db.commit()

    try:
        image = storage.get_file_store().read(receipt.storage_key)
        result = ocr.get_ocr_provider().read_text(image)
    except (OcrUnavailableError, FileNotFoundError) as exc:
        logger.warning(
            "Receipt could not be read",
            extra={"receipt_id": str(receipt.id), "reason": type(exc).__name__},
        )
        _finish(db, user_id, receipt_id, failure_reason=OCR_UNAVAILABLE)
        return

    text = receipt_parsing.mask_personal_details(result.text)
    today = _today(db, user).date()
    kind = receipt.kind
    if kind == "receipt" and receipt_parsing.looks_like_upi_screenshot(text):
        kind = "upi_screenshot"
    if kind == "upi_screenshot":
        extracted = receipt_parsing.parse_upi_screenshot(text, today)
    else:
        extracted = receipt_parsing.parse_receipt(text, today)
    extracted["ocr_confidence"] = result.confidence
    upi_reference = extracted.get("upi_reference")
    if upi_reference:
        earlier = repo.other_with_upi_reference(db, user_id, upi_reference, receipt_id)
        if earlier is not None:
            # The same payment from a second screenshot: warn, the user decides.
            extracted["warnings"].append("duplicate_upi_reference")
            extracted["duplicate_of"] = str(earlier)
    _finish(
        db,
        user_id,
        receipt_id,
        kind=kind,
        provider=result.provider,
        text=text,
        extracted=extracted,
        upi_reference=upi_reference,
    )
    logger.info("Receipt read", extra={"receipt_id": str(receipt_id), "kind": kind})


def _finish(
    db: Session,
    user_id: uuid.UUID,
    receipt_id: uuid.UUID,
    *,
    failure_reason: str | None = None,
    kind: str | None = None,
    provider: str | None = None,
    text: str | None = None,
    extracted: dict[str, Any] | None = None,
    upi_reference: str | None = None,
) -> None:
    # Locked and read again: the user may have confirmed the receipt meanwhile, and a
    # confirmed receipt must stay confirmed.
    receipt = repo.get_for_update(db, user_id, receipt_id)
    if receipt is None:
        db.rollback()
        return
    if receipt.status != "confirmed":
        receipt.status = "failed" if failure_reason else "processed"
    receipt.failure_reason = failure_reason
    receipt.processed_at = datetime.now(UTC)
    if failure_reason is None:
        receipt.kind = kind or receipt.kind
        receipt.ocr_provider = provider
        receipt.ocr_raw_text = text
        receipt.extracted = extracted
        receipt.upi_reference = upi_reference
    db.commit()


def process_in_background(
    sessions: SessionFactory, user_id: uuid.UUID, receipt_id: uuid.UUID
) -> None:
    """Run after the response. Any unexpected error marks the receipt failed instead of
    leaving it `processing` for ever."""
    with sessions() as db:
        try:
            process(db, user_id, receipt_id)
        except Exception:
            logger.exception("Reading a receipt failed", extra={"receipt_id": str(receipt_id)})
            db.rollback()
            _finish(db, user_id, receipt_id, failure_reason=OCR_ERROR)


def prepare_reprocess(db: Session, user_id: uuid.UUID, receipt_id: uuid.UUID) -> Receipt:
    """Put a receipt back to `pending` so it is read again (for example after a failure)."""
    receipt = repo.get_for_update(db, user_id, receipt_id)
    if receipt is None:
        raise NotFoundError("Receipt not found.")
    if receipt.status == "confirmed":
        raise ConflictError(
            "This receipt is already saved as a transaction.", code="receipt_already_confirmed"
        )
    receipt.status = "pending"
    receipt.failure_reason = None
    db.commit()
    return receipt


def confirm(
    db: Session, user: User, receipt_id: uuid.UUID, fields: Mapping[str, object]
) -> Transaction:
    """Create the reviewed transaction and link the receipt to it, in one commit."""
    receipt = repo.get_for_update(db, user.id, receipt_id)
    if receipt is None:
        raise NotFoundError("Receipt not found.")
    if receipt.status == "confirmed" or receipt.transaction_id is not None:
        db.rollback()
        raise ConflictError(
            "This receipt is already saved as a transaction.", code="receipt_already_confirmed"
        )
    transaction = transaction_service.add_transaction(db, user, fields, source="receipt")
    receipt.transaction_id = transaction.id
    receipt.status = "confirmed"
    db.commit()
    logger.info("Receipt confirmed", extra={"receipt_id": str(receipt.id)})
    return transaction


def delete_files(keys: Iterable[str], store: FileStore | None = None) -> None:
    """Remove stored images after their rows are gone. A failure is logged, not raised, so
    one bad file cannot stop the others from being deleted."""
    store = store or storage.get_file_store()
    for key in keys:
        try:
            store.delete(key)
        except OSError:
            logger.exception("Could not delete a receipt image", extra={"storage_key": key})


def delete_user_files(user_id: uuid.UUID, store: FileStore | None = None) -> None:
    store = store or storage.get_file_store()
    try:
        store.delete_prefix(f"receipts/{user_id}")
    except OSError:
        logger.exception("Could not delete an account's receipt images")
