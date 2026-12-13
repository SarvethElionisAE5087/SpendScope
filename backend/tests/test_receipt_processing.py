"""Reading uploaded receipts and confirming them (T-509, T-519, T-521).

The OCR provider is the fake from tests/ocr_support.py: each test says what text the image
"contains". Real Tesseract runs are in test_ocr_tesseract.py.
"""

import uuid
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import Receipt, Transaction
from app.services import receipt_parsing, receipt_service
from tests.image_support import jpeg_bytes, png_bytes
from tests.ocr_support import FakeOcrProvider
from tests.receipt_support import URL, Uploader
from tests.test_receipt_parsing import GPAY, GPAY_CROPPED, PAYTM_FAILED, SUPERMARKET

pytestmark = pytest.mark.integration


def stored(db_session: Session, receipt_id: str) -> Receipt:
    db_session.expire_all()
    receipt = db_session.get(Receipt, uuid.UUID(receipt_id))
    assert receipt is not None
    return receipt


def expense(**overrides: Any) -> dict[str, Any]:
    return {"type": "expense", "amount": "566.00", "occurred_on": "2026-11-29", **overrides}


def a_category(uploader: Uploader) -> str:
    response = uploader.client.post(
        "/api/v1/categories",
        headers=uploader.headers,
        json={"name": "Groceries+", "kind": "expense"},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def test_a_receipt_is_read_after_the_upload(
    uploader: Uploader, ocr_provider: FakeOcrProvider
) -> None:
    ocr_provider.text = SUPERMARKET

    uploaded = uploader.receipt(jpeg_bytes())

    assert uploaded["status"] == "pending"  # the answer comes before the reading
    receipt = uploader.get(f"/{uploaded['id']}").json()
    assert receipt["status"] == "processed"
    assert receipt["kind"] == "receipt"
    assert receipt["processed_at"] is not None
    assert receipt["extracted"]["merchant"] == "FRESH MART SUPERMARKET"
    assert receipt["extracted"]["total"] == "566.00"
    assert receipt["extracted"]["date"] == "2026-11-29"
    assert receipt["extracted"]["ocr_confidence"] == 0.9


def test_phone_numbers_and_upi_ids_never_reach_the_database(
    uploader: Uploader, ocr_provider: FakeOcrProvider, db_session: Session
) -> None:
    ocr_provider.text = GPAY + "\nCall +91 98765 43210\n"

    uploaded = uploader.receipt(png_bytes(), kind="upi_screenshot")

    raw = stored(db_session, uploaded["id"]).ocr_raw_text or ""
    assert "okaxis" not in raw
    assert "okhdfcbank" not in raw
    assert "98765" not in raw
    assert "[UPI ID]" in raw
    assert "[phone]" in raw
    assert "ocr_raw_text" not in uploader.get(f"/{uploaded['id']}").json()


def test_a_upi_screenshot_is_recognised_even_when_sent_as_a_receipt(
    uploader: Uploader, ocr_provider: FakeOcrProvider, db_session: Session
) -> None:
    ocr_provider.text = GPAY

    uploaded = uploader.receipt(png_bytes())

    receipt = uploader.get(f"/{uploaded['id']}").json()
    assert receipt["kind"] == "upi_screenshot"
    assert receipt["extracted"]["payee_name"] == "FRESH MART"
    assert receipt["extracted"]["amount"] == "450.00"
    assert receipt["extracted"]["payment_status"] == "success"
    assert stored(db_session, uploaded["id"]).upi_reference == "534912345678"


def test_a_cropped_paid_to_screen_sent_as_a_receipt_is_read_as_upi(
    uploader: Uploader, ocr_provider: FakeOcrProvider, db_session: Session
) -> None:
    ocr_provider.text = GPAY_CROPPED + "+91 cocee *1234\n"

    uploaded = uploader.receipt(jpeg_bytes())

    receipt = uploader.get(f"/{uploaded['id']}").json()
    assert receipt["kind"] == "upi_screenshot"
    assert receipt["extracted"]["payee_name"] == "Kavya Raman R"
    assert receipt["extracted"]["amount"] == "500.00"
    assert receipt["extracted"]["currency"] == "INR"
    raw = stored(db_session, uploaded["id"]).ocr_raw_text or ""
    assert "1234" not in raw
    assert "+91 ****[PHONE]" in raw


def test_a_second_screenshot_of_the_same_payment_is_flagged(
    uploader: Uploader, ocr_provider: FakeOcrProvider
) -> None:
    ocr_provider.text = GPAY
    first = uploader.receipt(png_bytes((300, 600)))
    second = uploader.receipt(png_bytes((310, 600)))  # another file, same UTR

    extracted = uploader.get(f"/{second['id']}").json()["extracted"]

    assert "duplicate_upi_reference" in extracted["warnings"]
    assert extracted["duplicate_of"] == first["id"]


def test_a_failed_payment_is_read_but_flagged(
    uploader: Uploader, ocr_provider: FakeOcrProvider
) -> None:
    ocr_provider.text = PAYTM_FAILED

    uploaded = uploader.receipt(png_bytes(), kind="upi_screenshot")

    extracted = uploader.get(f"/{uploaded['id']}").json()["extracted"]
    assert extracted["payment_status"] == "failed"
    assert extracted["warnings"] == ["payment_failed"]


def test_when_ocr_cannot_run_the_receipt_fails_and_can_be_read_again(
    uploader: Uploader, ocr_provider: FakeOcrProvider
) -> None:
    ocr_provider.unavailable = True
    uploaded = uploader.receipt()

    failed = uploader.get(f"/{uploaded['id']}").json()
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == receipt_service.OCR_UNAVAILABLE
    assert failed["extracted"] is None

    ocr_provider.unavailable = False
    ocr_provider.text = SUPERMARKET
    response = uploader.client.post(f"{URL}/{uploaded['id']}/reprocess", headers=uploader.headers)

    assert response.status_code == 202
    assert response.json()["status"] == "pending"
    again = uploader.get(f"/{uploaded['id']}").json()
    assert again["status"] == "processed"
    assert again["failure_reason"] is None
    assert again["extracted"]["total"] == "566.00"


def test_an_unexpected_error_while_reading_marks_the_receipt_failed(
    uploader: Uploader, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object) -> None:
        raise RuntimeError("bug")

    monkeypatch.setattr(receipt_parsing, "parse_receipt", broken)

    uploaded = uploader.receipt()

    receipt = uploader.get(f"/{uploaded['id']}").json()
    assert receipt["status"] == "failed"
    assert receipt["failure_reason"] == receipt_service.OCR_ERROR


def test_confirming_creates_the_transaction_and_links_the_receipt(
    uploader: Uploader, ocr_provider: FakeOcrProvider
) -> None:
    ocr_provider.text = SUPERMARKET
    uploaded = uploader.receipt()
    category_id = a_category(uploader)

    response = uploader.client.post(
        f"{URL}/{uploaded['id']}/confirm",
        headers=uploader.headers,
        json=expense(category_id=category_id, merchant="Fresh Mart", payment_method="upi"),
    )

    assert response.status_code == 201, response.text
    transaction = response.json()
    assert transaction["source"] == "receipt"
    assert transaction["receipt_id"] == uploaded["id"]
    assert transaction["amount"] == "566.00"
    assert response.headers["Location"] == f"/api/v1/transactions/{transaction['id']}"
    receipt = uploader.get(f"/{uploaded['id']}").json()
    assert receipt["status"] == "confirmed"
    assert receipt["transaction_id"] == transaction["id"]
    listed = uploader.client.get("/api/v1/transactions", headers=uploader.headers).json()
    assert [item["receipt_id"] for item in listed["items"]] == [uploaded["id"]]


def test_a_receipt_is_confirmed_once(uploader: Uploader) -> None:
    uploaded = uploader.receipt()
    category_id = a_category(uploader)
    first = uploader.client.post(
        f"{URL}/{uploaded['id']}/confirm",
        headers=uploader.headers,
        json=expense(category_id=category_id),
    )

    again = uploader.client.post(
        f"{URL}/{uploaded['id']}/confirm",
        headers=uploader.headers,
        json=expense(category_id=category_id),
    )
    reprocess = uploader.client.post(f"{URL}/{uploaded['id']}/reprocess", headers=uploader.headers)

    assert first.status_code == 201
    assert again.status_code == 409
    assert again.json()["code"] == "receipt_already_confirmed"
    assert reprocess.status_code == 409
    transactions = uploader.client.get("/api/v1/transactions", headers=uploader.headers).json()
    assert len(transactions["items"]) == 1


def test_an_invalid_transaction_leaves_the_receipt_unconfirmed(
    uploader: Uploader, db_session: Session
) -> None:
    uploaded = uploader.receipt()

    # An expense needs a category: refused, and nothing is linked.
    response = uploader.client.post(
        f"{URL}/{uploaded['id']}/confirm", headers=uploader.headers, json=expense()
    )

    assert response.status_code == 422
    receipt = stored(db_session, uploaded["id"])
    assert receipt.status == "processed"
    assert receipt.transaction_id is None


def test_reading_again_never_undoes_a_confirmation(uploader: Uploader, db_session: Session) -> None:
    uploaded = uploader.receipt()
    category_id = a_category(uploader)
    uploader.client.post(
        f"{URL}/{uploaded['id']}/confirm",
        headers=uploader.headers,
        json=expense(category_id=category_id),
    )

    receipt_service.process(db_session, uploader.user.id, uuid.UUID(uploaded["id"]))
    receipt_service._finish(db_session, uploader.user.id, uuid.UUID(uploaded["id"]))

    receipt = stored(db_session, uploaded["id"])
    assert receipt.status == "confirmed"
    assert db_session.get(Transaction, receipt.transaction_id) is not None
