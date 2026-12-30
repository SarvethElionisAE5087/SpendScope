"""From OCR text to suggested fields (T-509, T-519; app/services/receipt_parsing.py).

The texts imitate what Tesseract returns: upper case, stray symbols, columns run together.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.services.receipt_parsing import (
    amounts_in,
    find_date,
    find_time,
    looks_like_upi_screenshot,
    mask_personal_details,
    parse_receipt,
    parse_upi_screenshot,
)

TODAY = date(2026, 12, 8)

SUPERMARKET = """\
FRESH MART SUPERMARKET
No. 12, Anna Salai, Chennai 600002
GSTIN: 33AABCU9603R1ZM
Ph: 98765 43210
TAX INVOICE
Bill No: FM/2026/04512   Date: 29/11/2026  18:42
Item            Qty   Rate    Amount
Milk 1L          2    60.00   120.00
Basmati Rice 5kg 1   420.00   420.00
Sub Total                     540.00
CGST @2.5%                     12.86
SGST @2.5%                     12.86
Round Off                       0.28
Grand Total               Rs. 566.00
Total Qty: 3
Thank you! Visit again
"""

RESTAURANT = """\
Saravana Bhavan
T.Nagar, Chennai
Date : 05-Dec-2026   Time: 13:05
Table 7
Masala Dosa x2        240.00
Filter Coffee x2       80.00
Total                 320.00
GST 5%                 16.00
Net Amount            336.00
"""

GPAY = """\
Google Pay
To FRESH MART
fresh.mart@okaxis
₹450
Completed
5 Dec 2026, 7:42 pm
UPI transaction ID
534912345678
To: FRESH MART
From: Asha (asha.k@okhdfcbank)
"""

PHONEPE = """\
PhonePe
Transaction Successful
07:05 PM on 06 Dec 2026
Paid to
Ravi Kumar
+91 98765 43210
₹ 1,250.00
UTR: 634812345678
Debited from XXXXXXXX4321
"""

PAYTM_FAILED = """\
paytm
Payment Failed
Paid to
City Medicals
Rs 899
UPI Ref No: 734812345678
04 Dec 2026, 09:15 AM
"""


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Grand Total Rs. 1,23,456.78", ["123456.78"]),
        ("TOTAL INR450", ["450.00"]),
        ("CGST @2.5% 12.86", ["12.86"]),
        ("Date: 29/11/2026 18:42", []),
        ("GSTIN: 33AABCU9603R1ZM", []),
        ("Basmati Rice 5kg 1 420.00 420.00", ["1.00", "420.00", "420.00"]),
        ("₹450", ["450.00"]),
    ],
)
def test_amounts_skip_dates_times_percentages_and_codes(line: str, expected: list[str]) -> None:
    assert [str(value) for value in amounts_in(line)] == expected


def test_a_supermarket_bill() -> None:
    fields = parse_receipt(SUPERMARKET, TODAY)

    assert fields["merchant"] == "FRESH MART SUPERMARKET"
    assert fields["date"] == "2026-11-29"
    assert fields["total"] == "566.00"  # the grand total, not the sub total or quantity
    assert fields["tax"] == "25.72"  # CGST + SGST
    assert fields["currency"] == "INR"
    assert fields["confidence"]["total"] == 0.9
    assert fields["warnings"] == []


def test_a_restaurant_bill_uses_the_net_amount_over_a_plain_total() -> None:
    fields = parse_receipt(RESTAURANT, TODAY)

    assert fields["merchant"] == "Saravana Bhavan"
    assert fields["date"] == "2026-12-05"
    assert fields["total"] == "336.00"


def test_without_a_labelled_total_the_largest_amount_is_suggested_with_low_confidence() -> None:
    fields = parse_receipt("KIRANA STORE\nrice 120.00\noil 185.50\n305.50\n", TODAY)

    assert fields["total"] == "305.50"
    assert fields["confidence"]["total"] == 0.3


def test_an_empty_or_unreadable_image_gives_no_fields() -> None:
    fields = parse_receipt("", TODAY)

    assert fields["merchant"] is None
    assert fields["total"] is None
    assert fields["date"] is None
    assert fields["warnings"] == ["no_text_found"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Date: 29/11/2026", date(2026, 11, 29)),
        ("29-11-26", date(2026, 11, 29)),
        ("29.11.2026", date(2026, 11, 29)),
        ("2026-11-29", date(2026, 11, 29)),
        ("05-Dec-2026", date(2026, 12, 5)),
        ("5th December 2026", date(2026, 12, 5)),
        ("Dec 5, 2026", date(2026, 12, 5)),
        ("11/29/2026", date(2026, 11, 29)),  # month first only when day first is impossible
        ("31/12/2026", None),  # in the future
        ("01/01/2019", None),  # too old to be a new receipt
        ("Bill No 123/456/7890", None),
    ],
)
def test_dates_are_read_day_first(text: str, expected: date | None) -> None:
    assert find_date(text, TODAY)[0] == expected


def test_times_need_a_colon() -> None:
    assert find_time("₹12.50 paid") is None
    assert find_time("5 Dec 2026, 7:42 pm") is not None
    assert str(find_time("12:05 AM")) == "00:05:00"


def test_upi_ids_emails_and_phone_numbers_are_masked() -> None:
    masked = mask_personal_details(
        "To fresh.mart@okaxis from asha.k@okhdfcbank, mail a@b.com, call +91 98765 43210 "
        "or 9876543210; bill 566.00 UTR 534912345678"
    )

    assert "okaxis" not in masked
    assert "asha.k" not in masked
    assert "a@b.com" not in masked
    assert "98765" not in masked
    assert "9876543210" not in masked
    assert masked.count("[UPI ID]") == 3
    assert masked.count("[phone]") == 2
    assert "566.00" in masked
    assert "534912345678" in masked


def test_a_google_pay_screenshot() -> None:
    text = mask_personal_details(GPAY)
    fields = parse_upi_screenshot(text, TODAY)

    assert looks_like_upi_screenshot(text)
    assert fields["payment_app"] == "gpay"
    assert fields["payee_name"] == "FRESH MART"
    assert fields["amount"] == "450.00"
    assert fields["date"] == "2026-12-05"
    assert fields["paid_at"] == "2026-12-05T19:42"
    assert fields["upi_reference"] == "534912345678"
    assert fields["payment_status"] == "success"
    assert fields["warnings"] == []


def test_a_phonepe_screenshot_with_the_name_on_the_next_line() -> None:
    text = mask_personal_details(PHONEPE)
    fields = parse_upi_screenshot(text, TODAY)

    assert fields["payment_app"] == "phonepe"
    assert fields["payee_name"] == "Ravi Kumar"
    assert fields["amount"] == "1250.00"
    assert fields["paid_at"] == "2026-12-06T19:05"
    assert fields["upi_reference"] == "634812345678"
    assert "98765" not in text


def test_a_failed_payment_is_flagged() -> None:
    fields = parse_upi_screenshot(mask_personal_details(PAYTM_FAILED), TODAY)

    assert fields["payment_app"] == "paytm"
    assert fields["payment_status"] == "failed"
    assert fields["warnings"] == ["payment_failed"]
    assert fields["amount"] == "899.00"
    assert fields["upi_reference"] == "734812345678"
    assert fields["payee_name"] == "City Medicals"


def test_a_plain_receipt_is_not_taken_for_a_upi_screenshot() -> None:
    assert not looks_like_upi_screenshot(SUPERMARKET)
    assert not looks_like_upi_screenshot(RESTAURANT)


def test_amounts_are_exact_decimals() -> None:
    assert amounts_in("Total 0.10")[0] + amounts_in("Total 0.20")[0] == Decimal("0.30")


def test_common_ocr_slips_are_tolerated() -> None:
    slipped = SUPERMARKET.replace("29/11/2026", "29/1 1/2026").replace("Qty", "Oty")

    fields = parse_receipt(slipped, TODAY)

    assert fields["date"] == "2026-11-29"
    assert fields["total"] == "566.00"


def test_a_misread_tax_is_left_out_rather_than_guessed() -> None:
    # CGST and SGST are always equal; 42.86 is a misread 12.86.
    fields = parse_receipt(SUPERMARKET.replace("12.86\nSGST", "42.86\nSGST"), TODAY)

    assert fields["tax"] is None
    assert fields["total"] == "566.00"


# A cropped GPay "Paid to" screen as Tesseract read it on 2026-12-08 (names changed): the ₹
# came out as ¥, the payee's final initial as $, an icon as @, and no UTR is visible.
GPAY_CROPPED = """\
¥500.00
Paid to
Kavya Raman $
@ Banking name: Kavya Raman R
23 June 2026, 5:55pm
"""


def test_a_cropped_paid_to_screen_is_a_upi_screenshot() -> None:
    assert looks_like_upi_screenshot(GPAY_CROPPED)
    # "Paid to" alone, or "Banking name" before it, is not enough.
    assert not looks_like_upi_screenshot("Paid to\nKavya Raman\n500.00")
    assert not looks_like_upi_screenshot("Banking name: Kavya Raman R\nPaid to\nKavya Raman")


@pytest.mark.parametrize(
    "banking_name_line",
    ["", "@ Bankng nane: Kavya Raman R\n"],
    ids=["cropped_off", "misread_by_ocr"],
)
def test_a_paid_to_screen_without_a_readable_banking_name_is_a_upi_screenshot(
    banking_name_line: str,
) -> None:
    # Without the "Banking name:" line this was read as a receipt from a merchant called
    # "Paid to". The amount alone on the line above "Paid to" is enough.
    text = GPAY_CROPPED.replace("@ Banking name: Kavya Raman R\n", banking_name_line)
    fields = parse_upi_screenshot(mask_personal_details(text), TODAY)

    assert looks_like_upi_screenshot(text)
    assert fields["payee_name"] == "Kavya Raman"
    assert fields["amount"] == "500.00"
    assert fields["currency"] == "INR"
    assert fields["paid_at"] == "2026-06-23T17:55"


def test_paid_to_on_a_receipt_is_not_a_upi_screenshot() -> None:
    # "Paid to" under a labelled amount, or with words on the line above, stays a receipt.
    assert not looks_like_upi_screenshot("Total 500.00\nPaid to\nKavya Raman")
    assert not looks_like_upi_screenshot("FRESH MART\nPaid to: Kavya Raman\n500.00")


def test_the_banking_name_is_the_payee_without_ocr_noise() -> None:
    fields = parse_upi_screenshot(mask_personal_details(GPAY_CROPPED), TODAY)

    assert fields["payee_name"] == "Kavya Raman R"
    assert fields["amount"] == "500.00"
    assert fields["currency"] == "INR"
    assert fields["date"] == "2026-06-23"
    assert fields["paid_at"] == "2026-06-23T17:55"
    assert fields["upi_reference"] is None
    assert fields["warnings"] == []


def test_without_a_banking_name_the_paid_to_name_is_cleaned() -> None:
    text = "Paid to\n@ Kavya Raman $\nUPI transaction ID 534912345678\n₹500"

    assert parse_upi_screenshot(text, TODAY)["payee_name"] == "Kavya Raman"


def test_a_yen_sign_is_a_rupee_only_next_to_upi_wording() -> None:
    receipt_like = parse_receipt("Paid to\nKavya Raman\nTotal ¥500.00", TODAY)
    elsewhere = parse_receipt("TOKYO GIFT SHOP\nTotal ¥500", TODAY)

    assert receipt_like["currency"] == "INR"
    assert receipt_like["total"] == "500.00"
    assert elsewhere["currency"] is None


@pytest.mark.parametrize(
    "shown",
    ["+91 cocee *1234", "+91 sevee *5678", "+91 •••••1234", "+91 *****1234", "+91eeeee*1234"],
)
def test_partly_hidden_gpay_phone_numbers_are_masked(shown: str) -> None:
    masked = mask_personal_details(f"To Kavya Raman\n{shown}\n295\nCompleted")

    assert "+91 ****[PHONE]" in masked
    assert shown not in masked
    assert not any(tail in masked for tail in ("1234", "5678"))
    assert "295" in masked


def test_a_full_number_is_masked_whole_not_as_a_partial_one() -> None:
    assert mask_personal_details("call +91 98765 43210 now") == "call [phone] now"


# What GPay's full receipt shows below the payment (names and digits invented).
GPAY_FOOTER = """\
(2) State Bank 4321
@ Payment started
To: Mr Arjun Mehta
From: ASHA K (State Bank)
+***[UPI ID] on Google Pay
Debited from XXXXXXXX9876
A/c no. ••••5555
"""


def test_bank_account_digits_and_the_payer_line_are_masked() -> None:
    masked = mask_personal_details(GPAY_FOOTER)

    assert "State Bank XXXX[ACCOUNT]" in masked
    assert "Debited from XXXX[ACCOUNT]" in masked
    assert "A/c no. XXXX[ACCOUNT]" in masked
    assert "From: [PAYER]" in masked
    assert "ASHA" not in masked
    for digits in ("4321", "9876", "5555"):
        assert digits not in masked
    # The payee line stays: it is the merchant the user paid.
    assert "To: Mr Arjun Mehta" in masked


@pytest.mark.parametrize(
    "kept",
    [
        "Bank charges 2500.00",  # an amount, not account digits
        "State Bank of India",
        "From: 12/11/2026 To: 15/11/2026",  # a hotel stay keeps its dates
        "AC Room 1234",  # air conditioning, not an a/c number
        "Grand Total Rs. 566.00",
        "UPI transaction ID 534912345678",
    ],
)
def test_ordinary_receipt_text_is_not_masked_as_an_account(kept: str) -> None:
    assert mask_personal_details(kept) == kept


def test_masking_keeps_upi_parsing_working() -> None:
    fields = parse_upi_screenshot(mask_personal_details(GPAY + GPAY_FOOTER), TODAY)

    assert fields["payee_name"] == "FRESH MART"
    assert fields["amount"] == "450.00"
    assert fields["upi_reference"] == "534912345678"


# GPay's full payment receipt as Tesseract read it on 2026-12-08 (names, digits and IDs
# invented). The large "₹95" came out as "295" and the ₹ on the timeline as "%", once with
# the space after the amount lost ("%95sent").
GPAY_RECEIPT_95 = """\
To Arjun Mehta
+91 cocee *1234
295
@ Completed
19 Nov 2026, 2:24pm
() State Bank 4321
® Payment started
19 Nov 2026, 2:24pm
@ 295 was debited
2:25pm
® %95sent to Arjun Mehta
2:25pm
@ Payment completed
2:25pm
UPI transaction ID
534912345678
To: Mr Arjun Mehta Kumar
arjun.m@okaxis on Google Pay
From: ASHA K (State Bank)
asha.k@okhdfcbank on Google Pay
Google transaction ID
CICAgExampleId
"""

GPAY_RECEIPT_50 = """\
To Ravi Kumar
+91 *****5678
250
@ Completed
19 Jun 2026, 7:30pm
(2) State Bank 4321
® Payment started
19 Jun 2026, 7:30pm
@® %50 was debited
7:30 pm
® %50sent to Ravi Kumar
7:30 pm
@ Payment completed
7:30pm
UPI transaction ID
634812345678
To: RAVI KUMAR L
ravi.k@okicici on Google Pay
From: ASHA K (State Bank)
asha.k@okhdfcbank on Google Pay
"""


@pytest.mark.parametrize(
    ("text", "amount", "payee", "paid_at", "reference"),
    [
        (GPAY_RECEIPT_95, "95.00", "Arjun Mehta", "2026-11-19T14:24", "534912345678"),
        (GPAY_RECEIPT_50, "50.00", "Ravi Kumar", "2026-06-19T19:30", "634812345678"),
    ],
)
def test_a_rupee_sign_misread_as_percent_or_2_gives_the_real_gpay_amount(
    text: str, amount: str, payee: str, paid_at: str, reference: str
) -> None:
    masked = mask_personal_details(text)
    fields = parse_upi_screenshot(masked, TODAY)

    assert looks_like_upi_screenshot(masked)
    assert fields["amount"] == amount
    assert fields["payee_name"] == payee
    assert fields["paid_at"] == paid_at
    assert fields["upi_reference"] == reference
    assert fields["payment_app"] == "gpay"
    assert fields["payment_status"] == "success"


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("UPI transaction ID 534912345678\n¥ 120\n5% cashback", "120.00"),
        ("UPI transaction ID 534912345678\nCashback 5%\n%95 sent to Kavya Raman", "95.00"),
        ("UPI transaction ID 534912345678\n295\n₹95sent to Kavya Raman", "95.00"),
        # A % after a number is a percentage, never a rupee sign.
        ("UPI transaction ID 534912345678\n5%20 off\n450", "450.00"),
    ],
)
def test_on_a_upi_screen_a_yen_or_percent_before_digits_is_a_rupee(text: str, amount: str) -> None:
    assert parse_upi_screenshot(text, TODAY)["amount"] == amount


def test_a_percent_before_digits_is_not_a_rupee_on_a_receipt() -> None:
    fields = parse_receipt("CITY MEDICALS\nUPI\nDISCOUNT %10\nTOTAL 450.00", TODAY)

    assert fields["total"] == "450.00"
    assert fields["currency"] is None
