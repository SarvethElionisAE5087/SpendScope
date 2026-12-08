"""Receipt uploads (T-508): check and clean the image, store it privately, remember it.

- The image is re-encoded without metadata before it is stored (app/utils/images.py).
- The same file uploaded again returns the existing receipt, so retries never duplicate.
- Images are deleted with their receipt, with an erased transaction, and with the account.
- Reading the image (OCR, T-509) comes next; until then a new receipt stays `pending`.
"""

import hashlib
import logging
import uuid
from collections.abc import Iterable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PayloadTooLargeError, ValidationFailedError
from app.integrations import storage
from app.integrations.storage import FileStore
from app.models import Receipt
from app.repositories import receipt_repository as repo
from app.schemas.receipts import ReceiptKind, ReceiptRead
from app.utils.ids import new_id
from app.utils.images import ImageRejectedError, clean_image

logger = logging.getLogger(__name__)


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
