"""The signed-in user's receipts and UPI screenshots (T-508, docs/API_DOCUMENTATION.md §3.12).

Another user's receipt ID answers 404, exactly like one that does not exist. Images are only
ever served through this API to their owner; there are no public URLs.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.core.errors import PayloadTooLargeError
from app.schemas.receipts import ReceiptKind, ReceiptList, ReceiptRead, ReceiptUploaded
from app.services import receipt_service
from app.utils.images import MAX_IMAGE_BYTES

router = APIRouter(
    prefix="/receipts",
    tags=["receipts"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def upload_receipt(
    user: CurrentUser,
    db: DbSession,
    response: Response,
    file: Annotated[UploadFile, File(description="A JPEG or PNG image, at most 10 MB.")],
    kind: Annotated[ReceiptKind, Form()] = "receipt",
) -> ReceiptUploaded:
    """`202` for a new receipt; `200` with `duplicate: true` if this file was uploaded before."""
    data = file.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise PayloadTooLargeError("The image is larger than 10 MB.")
    receipt, duplicate = receipt_service.upload(db, user.id, data, kind)
    if duplicate:
        response.status_code = status.HTTP_200_OK
    return ReceiptUploaded(**receipt_service.to_read(receipt).model_dump(), duplicate=duplicate)


@router.get("")
def list_receipts(
    user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=100)] = 50
) -> ReceiptList:
    """Newest first."""
    return ReceiptList(items=receipt_service.list_receipts(db, user.id, limit))


@router.get("/{receipt_id}")
def get_receipt(receipt_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ReceiptRead:
    return receipt_service.to_read(receipt_service.get_receipt(db, user.id, receipt_id))


@router.get(
    "/{receipt_id}/image",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}}}},
)
def get_receipt_image(receipt_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    data, content_type = receipt_service.read_image(db, user.id, receipt_id)
    return Response(
        content=data,
        media_type=content_type,
        # A Response returned directly does not get the no_store header; set it here.
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{receipt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_receipt(receipt_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Deletes the receipt and its image at once; a linked transaction is kept."""
    receipt_service.delete_receipt(db, user.id, receipt_id)
