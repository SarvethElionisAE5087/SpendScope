"""/api/v1/receipts: upload, view and delete (T-508, docs/API_DOCUMENTATION.md §3.12)."""

import io
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.storage import LocalFileStore
from app.models import Receipt, Transaction, User
from app.services.account_service import purge_deleted_accounts
from app.services.retention_service import purge_deleted_items
from app.utils.images import MAX_IMAGE_BYTES
from tests.auth_support import bearer, sign_in
from tests.image_support import jpeg_bytes, png_bytes

pytestmark = pytest.mark.integration

URL = "/api/v1/receipts"


class Uploader:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])

    def upload(self, data: bytes, name: str = "receipt.jpg", **form: str) -> Any:
        return self.client.post(
            URL,
            headers=self.headers,
            files={"file": (name, data, "image/jpeg")},
            data=form,
        )

    def receipt(self, data: bytes | None = None, **form: str) -> dict[str, Any]:
        response = self.upload(data or jpeg_bytes(gps=True), **form)
        assert response.status_code == 202, response.text
        result: dict[str, Any] = response.json()
        return result

    def get(self, path: str = "") -> Any:
        return self.client.get(f"{URL}{path}", headers=self.headers)


@pytest.fixture
def uploader(client: TestClient, user_factory: Callable[..., User]) -> Uploader:
    return Uploader(client, user_factory())


def stored_files(store: LocalFileStore) -> list[str]:
    return sorted(
        str(path.relative_to(store.root)).replace("\\", "/")
        for path in store.root.rglob("*")
        if path.is_file()
    )


def test_an_uploaded_photo_is_stored_privately_without_its_metadata(
    uploader: Uploader, file_store: LocalFileStore
) -> None:
    receipt = uploader.receipt(jpeg_bytes(gps=True, comment=b"home"))

    assert receipt["status"] == "pending"
    assert receipt["kind"] == "receipt"
    assert receipt["content_type"] == "image/jpeg"
    assert receipt["duplicate"] is False
    assert receipt["extracted"] is None
    assert receipt["transaction_id"] is None
    assert not {"user_id", "storage_key", "sha256", "ocr_raw_text"} & receipt.keys()
    assert stored_files(file_store) == [f"receipts/{uploader.user.id}/{receipt['id']}.jpg"]
    stored = file_store.read(f"receipts/{uploader.user.id}/{receipt['id']}.jpg")
    assert receipt["file_size_bytes"] == len(stored)
    assert dict(Image.open(io.BytesIO(stored)).getexif()) == {}


def test_a_upi_screenshot_can_be_marked_as_such(uploader: Uploader) -> None:
    receipt = uploader.receipt(png_bytes(), kind="upi_screenshot")

    assert receipt["kind"] == "upi_screenshot"
    assert receipt["content_type"] == "image/png"


def test_the_same_file_again_returns_the_first_receipt(
    uploader: Uploader, db_session: Session
) -> None:
    image = jpeg_bytes(color="beige")
    first = uploader.receipt(image)

    again = uploader.upload(image)

    assert again.status_code == 200
    assert again.json()["id"] == first["id"]
    assert again.json()["duplicate"] is True
    count = select(func.count()).select_from(Receipt).where(Receipt.user_id == uploader.user.id)
    assert db_session.scalar(count) == 1


def test_two_users_may_upload_the_same_file(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    image = jpeg_bytes(color="khaki")
    asha, ravi = Uploader(client, user_factory()), Uploader(client, user_factory())

    assert asha.receipt(image)["id"] != ravi.receipt(image)["id"]


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"MZ\x90\x00 not an image", "unsupported_file_type"),
        (b"%PDF-1.7\n", "unsupported_file_type"),
        (b"\xff\xd8\xff\xe0 broken", "invalid_image"),
    ],
    ids=["exe", "pdf", "corrupt"],
)
def test_files_that_are_not_images_are_refused_and_not_stored(
    uploader: Uploader, file_store: LocalFileStore, data: bytes, code: str
) -> None:
    response = uploader.upload(data, name="receipt.jpg")

    assert response.status_code == 422
    assert response.json()["code"] == code
    assert response.json()["errors"][0]["field"] == "file"
    assert stored_files(file_store) == []


def test_a_file_over_10_mb_is_refused(uploader: Uploader, file_store: LocalFileStore) -> None:
    response = uploader.upload(b"\xff\xd8\xff" + b"\x00" * MAX_IMAGE_BYTES)

    assert response.status_code == 413
    assert response.json()["code"] == "file_too_large"
    assert stored_files(file_store) == []


def test_an_unknown_kind_and_a_missing_file_are_refused(uploader: Uploader) -> None:
    assert uploader.upload(jpeg_bytes(), kind="bank_statement").status_code == 422
    response = uploader.client.post(URL, headers=uploader.headers, data={"kind": "receipt"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "file"


def test_receipts_are_listed_newest_first(uploader: Uploader) -> None:
    ids = [uploader.receipt(jpeg_bytes(color=color))["id"] for color in ("red", "green", "blue")]

    listed = [item["id"] for item in uploader.get().json()["items"]]
    limited = [item["id"] for item in uploader.get("?limit=2").json()["items"]]

    assert listed == ids[::-1]
    assert limited == ids[:0:-1]


def test_the_image_is_served_only_to_its_owner_and_never_cached(
    uploader: Uploader, file_store: LocalFileStore
) -> None:
    receipt = uploader.receipt(png_bytes())

    response = uploader.get(f"/{receipt['id']}/image")

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "image/png"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.content == file_store.read(f"receipts/{uploader.user.id}/{receipt['id']}.png")
    assert uploader.get(f"/{receipt['id']}").json()["id"] == receipt["id"]
    assert uploader.get(f"/{receipt['id']}").headers["Cache-Control"] == "no-store"


def test_deleting_a_receipt_removes_its_image_at_once(
    uploader: Uploader, file_store: LocalFileStore
) -> None:
    receipt = uploader.receipt()

    response = uploader.client.delete(f"{URL}/{receipt['id']}", headers=uploader.headers)

    assert response.status_code == 204
    assert uploader.get(f"/{receipt['id']}").status_code == 404
    assert uploader.get(f"/{receipt['id']}/image").status_code == 404
    assert stored_files(file_store) == []


def test_a_missing_image_file_answers_404(uploader: Uploader, file_store: LocalFileStore) -> None:
    receipt = uploader.receipt()
    file_store.delete(f"receipts/{uploader.user.id}/{receipt['id']}.jpg")

    assert uploader.get(f"/{receipt['id']}/image").status_code == 404


def test_purging_an_account_removes_its_images(
    client: TestClient,
    user_factory: Callable[..., User],
    db_session: Session,
    file_store: LocalFileStore,
) -> None:
    leaving, staying = Uploader(client, user_factory()), Uploader(client, user_factory())
    leaving.receipt(jpeg_bytes(color="red"))
    kept = staying.receipt(jpeg_bytes(color="red"))
    leaving.user.deletion_requested_at = datetime.now(UTC) - timedelta(days=31)
    db_session.flush()

    assert purge_deleted_accounts(db_session) == 1

    assert stored_files(file_store) == [f"receipts/{staying.user.id}/{kept['id']}.jpg"]


def link(
    db_session: Session, receipt_id: str, owner: User, deleted_days_ago: int | None = None
) -> None:
    """Attach the receipt to a new transaction of `owner` (confirming comes with T-509)."""
    deleted_at = (
        None if deleted_days_ago is None else datetime.now(UTC) - timedelta(days=deleted_days_ago)
    )
    transaction = Transaction(
        user_id=owner.id,
        type="income",
        amount=1,
        currency="INR",
        occurred_on=datetime.now(UTC).date(),
        deleted_at=deleted_at,
    )
    db_session.add(transaction)
    db_session.flush()
    receipt = db_session.get(Receipt, uuid.UUID(receipt_id))
    assert receipt is not None
    receipt.transaction_id = transaction.id
    db_session.flush()


def test_erasing_a_deleted_transaction_erases_its_receipt_and_image(
    uploader: Uploader, db_session: Session, file_store: LocalFileStore
) -> None:
    erased = uploader.receipt(jpeg_bytes(color="navy"))
    recent = uploader.receipt(jpeg_bytes(color="teal"))
    link(db_session, erased["id"], uploader.user, deleted_days_ago=31)
    link(db_session, recent["id"], uploader.user, deleted_days_ago=5)

    removed = purge_deleted_items(db_session)

    assert removed["receipts"] == 1
    assert removed["transactions"] == 1
    assert uploader.get(f"/{erased['id']}").status_code == 404
    assert stored_files(file_store) == [f"receipts/{uploader.user.id}/{recent['id']}.jpg"]


def test_a_receipt_cannot_be_linked_to_another_users_transaction(
    client: TestClient, user_factory: Callable[..., User], db_session: Session
) -> None:
    asha, ravi = Uploader(client, user_factory()), Uploader(client, user_factory())
    receipt = asha.receipt()

    with pytest.raises(IntegrityError):
        link(db_session, receipt["id"], ravi.user)


def test_the_data_export_lists_receipts_without_storage_paths(uploader: Uploader) -> None:
    receipt = uploader.receipt()

    export = uploader.client.post("/api/v1/users/me/export", headers=uploader.headers)

    assert export.status_code == 200, export.text
    rows = export.json()["receipts"]
    assert [row["id"] for row in rows] == [receipt["id"]]
    assert "storage_key" not in rows[0]
