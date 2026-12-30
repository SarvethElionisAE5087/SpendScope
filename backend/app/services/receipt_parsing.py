"""From OCR text to suggested fields (T-509 receipts, T-519 UPI payment screenshots).

Heuristics for Indian receipts and UPI apps (GPay, PhonePe, Paytm, BHIM). Every value is
only a suggestion: the user checks it in the quick-add form and nothing is saved without
that confirmation (docs/API_DOCUMENTATION.md §3.15). A field that cannot be read is None.

Before any text is stored, UPI IDs and phone numbers are masked (`mask_personal_details`).
Amounts are returned as decimal strings with two places, dates as ISO strings.
"""

import re
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

MERCHANT_MAX_LENGTH = 120
# Dates outside this window are almost always misread digits.
MAX_DATE_AGE = timedelta(days=3 * 366)

# --- masking ---------------------------------------------------------------------------

# name@bank (UPI ID) and name@domain.tld (email): the part before "@" identifies a person.
_UPI_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}@[A-Za-z][A-Za-z0-9.-]{0,64}")
# Indian mobile numbers, with or without +91 and a space or dash in the middle.
_PHONE = re.compile(r"(?<![\d])(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?![\d])")
# A number GPay shows only in part, "+91 •••••1234": OCR reads the dots as letters or
# digits ("+91 cocee *1234"), which the full-number pattern above does not recognise.
_PARTIAL_PHONE = re.compile(r"\+91\s*[a-zA-Z0-9•*]{3,8}\s*\*?\d{4}(?!\d)")
# The last four digits of a bank account, as payment screens show them:
# "XXXXXXXX4321" or "••••4321" (hidden digits read as X, *, • or letters by OCR),
# "State Bank 4321" (bank name, then the account's last four), "A/c no. 4321".
_HIDDEN_ACCOUNT = re.compile(r"(?<![A-Za-z0-9])(?:[Xx*•]{2,})\s?\d{4}(?![\d.,])")
_BANK_THEN_DIGITS = re.compile(r"(\bbank\b)[\s:,-]*\d{4}(?![\d.,])", re.IGNORECASE)
_ACCOUNT_LABEL = re.compile(
    r"(\ba/c\b\.?(?:\s*no\.?)?|\baccount(?:\s*no\.?)?)[\s:#-]*[Xx*•]*\d{4}(?![\d.,])",
    re.IGNORECASE,
)
# GPay's payer line, "From: <your name> (<your bank>)": the person paying, not the payee.
# Only when a name follows, so "From: 12/11/2026" on a hotel bill keeps its date.
_PAYER_LINE = re.compile(r"^(\W*from\s*:)\s*(?=[^\W\d_]).*$", re.IGNORECASE | re.MULTILINE)
UPI_ID_MASK = "[UPI ID]"
PHONE_MASK = "[phone]"
PARTIAL_PHONE_MASK = "+91 ****[PHONE]"
ACCOUNT_MASK = "XXXX[ACCOUNT]"
PAYER_MASK = "[PAYER]"


def mask_personal_details(text: str) -> str:
    """Mask what identifies people or accounts before any OCR text is stored.

    Order matters: UPI IDs and emails first, then full phone numbers, then partly hidden
    ones (so a full number is never cut into a partial match), then account digits, and
    last the payer line.
    """
    text = _UPI_ID.sub(UPI_ID_MASK, text)
    text = _PHONE.sub(PHONE_MASK, text)
    text = _PARTIAL_PHONE.sub(PARTIAL_PHONE_MASK, text)
    text = _HIDDEN_ACCOUNT.sub(ACCOUNT_MASK, text)
    text = _BANK_THEN_DIGITS.sub(rf"\1 {ACCOUNT_MASK}", text)
    text = _ACCOUNT_LABEL.sub(rf"\1 {ACCOUNT_MASK}", text)
    return _PAYER_LINE.sub(rf"\1 {PAYER_MASK}", text)


# --- amounts -----------------------------------------------------------------------------

# 1,23,456.78 (Indian grouping), 123,456.78, 1234.5 or 450. Never part of a word or a longer
# number (GSTIN, 450ml), a percentage, a date (05/12) or a time (12:30).
_AMOUNT = re.compile(
    r"(?<![A-Za-z0-9.,:/])(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d{1,2}))?"
    r"(?![A-Za-z0-9%:/]|\s*%|[.,]\d)"
)
# ₹, Rs, Rs. or INR, also written straight before the digits (Rs450).
_RUPEE = re.compile(r"₹|\b(?:rs|inr)(?![a-z])\.?", re.IGNORECASE)


def _money(whole: str, fraction: str | None) -> Decimal | None:
    try:
        value = Decimal(whole.replace(",", "") + "." + (fraction or "0"))
    except InvalidOperation:
        return None
    return value.quantize(Decimal("0.01")) if value > 0 else None


def amounts_in(line: str) -> list[Decimal]:
    # "Rs.450" and "INR450": the rupee marker must not hide the amount after it.
    line = _RUPEE.sub(" ", line)
    found = (_money(m.group(1), m.group(2)) for m in _AMOUNT.finditer(line))
    return [value for value in found if value is not None]


def _text(value: Decimal | None) -> str | None:
    return None if value is None else f"{value:.2f}"


# --- dates and times -----------------------------------------------------------------------

_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        start=1,
    )
    for name in names
}
_MONTH = (
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_NUMERIC_DATE = re.compile(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})(?!\d)")
_ISO_DATE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DAY_MONTH_NAME = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[\s/-]*{_MONTH}[a-z]*[\s/,'-]*(\d{{4}}|\d{{2}})(?!\d)",
    re.IGNORECASE,
)
_MONTH_NAME_DAY = re.compile(rf"{_MONTH}[a-z]*\.?\s+(\d{{1,2}}),?\s+(\d{{4}})(?!\d)", re.IGNORECASE)
_TIME = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap]\.?\s?m\.?)?(?!\d)", re.I)


_SPLIT_DATE_DIGITS = re.compile(r"(?<!\d)(\d) (\d)(?=[/.-]\d)")


def _year(text: str) -> int:
    return 2000 + int(text) if len(text) == 2 else int(text)


def _plausible(day: int, month: int, year: int, today: date) -> date | None:
    try:
        found = date(year, month, day)
    except ValueError:
        return None
    if found > today + timedelta(days=1) or found < today - MAX_DATE_AGE:
        return None
    return found


def find_date(text: str, today: date) -> tuple[date | None, float]:
    """The first plausible date, day first as in India, and a confidence."""
    # OCR sometimes splits a two-digit number: "29/1 1/2026" is 29/11/2026.
    text = _SPLIT_DATE_DIGITS.sub(r"\1\2", text)
    candidates: list[tuple[int, date, float]] = []
    for match in _ISO_DATE.finditer(text):
        year, month, day = (int(g) for g in match.groups())
        if found := _plausible(day, month, year, today):
            candidates.append((match.start(), found, 0.9))
    for match in _DAY_MONTH_NAME.finditer(text):
        month = _MONTHS[match.group(2).lower()[:3]]
        if found := _plausible(int(match.group(1)), month, _year(match.group(3)), today):
            candidates.append((match.start(), found, 0.9))
    for match in _MONTH_NAME_DAY.finditer(text):
        month = _MONTHS[match.group(1).lower()[:3]]
        if found := _plausible(int(match.group(2)), month, int(match.group(3)), today):
            candidates.append((match.start(), found, 0.85))
    for match in _NUMERIC_DATE.finditer(text):
        first, second, year = int(match.group(1)), int(match.group(2)), _year(match.group(3))
        if found := _plausible(first, second, year, today):
            candidates.append((match.start(), found, 0.85))
        elif found := _plausible(second, first, year, today):  # month first, less likely
            candidates.append((match.start(), found, 0.5))
    if not candidates:
        return None, 0.0
    _, found, confidence = min(candidates, key=lambda candidate: candidate[0])
    return found, confidence


def find_time(text: str) -> time | None:
    for match in _TIME.finditer(text):
        hour, minute, half = int(match.group(1)), int(match.group(2)), match.group(3)
        if half:
            if not 1 <= hour <= 12:
                continue
            is_pm = half.lower().startswith("p")
            hour = hour % 12 + (12 if is_pm else 0)
        if hour < 24 and minute < 60:
            return time(hour, minute)
    return None


# --- receipts (T-509) ----------------------------------------------------------------------

# Strongest label first; the number is the confidence given to an amount found with it.
_TOTAL_LABELS: tuple[tuple[re.Pattern[str], float], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), confidence)
    for pattern, confidence in (
        (r"grand\s*total", 0.9),
        (r"net\s*(?:amount|payable|total|amt)|amount\s*payable|net\s*bill", 0.9),
        (r"total\s*(?:amount|amt|payable|due|bill|value)|bill\s*(?:amount|amt|total)", 0.8),
        (r"amount\s*(?:paid|due)|to\s*pay|\btotal\b", 0.7),
    )
)
_NOT_A_TOTAL = re.compile(
    # "Oty" and "Qly": how OCR often reads "Qty".
    r"sub\s*-?\s*total|total\s*(?:qty|oty|qly|quantity|items?|savings?|discount|tax|gst|cgst|sgst)"
    r"|items?\s*total|no\.?\s*of\s*items|you\s*saved|round(?:ing)?\s*off",
    re.IGNORECASE,
)
_TOTAL_TAX = re.compile(r"total\s*(?:tax|gst)|tax\s*(?:amount|amt)|gst\s*(?:amount|amt)", re.I)
_TAX_PART = re.compile(r"^\W*(c\s*gst|s\s*gst|i\s*gst|ut\s*gst)\b", re.IGNORECASE)
_HEADER_WORDS = re.compile(
    r"tax\s*invoice|retail\s*invoice|invoice|cash\s*memo|bill\s*of\s*supply|receipt|bill\b"
    r"|gstin|gst\s*no|fssai|cin\b|pan\b|phone|ph\b|tel\b|mob|welcome|original|duplicate"
    r"|customer\s*copy|date|time|thank",
    re.IGNORECASE,
)


def _last_amount(lines: list[str], index: int) -> Decimal | None:
    """The last amount on the line, or else the first on the next line."""
    found = amounts_in(lines[index])
    if found:
        return found[-1]
    if index + 1 < len(lines):
        following = amounts_in(lines[index + 1])
        return following[0] if following else None
    return None


def find_total(lines: list[str]) -> tuple[Decimal | None, float]:
    best: tuple[float, int, Decimal] | None = None
    for index, line in enumerate(lines):
        if _NOT_A_TOTAL.search(line):
            continue
        for pattern, confidence in _TOTAL_LABELS:
            if pattern.search(line):
                amount = _last_amount(lines, index)
                # Higher confidence wins; on a tie the lower line (later on the receipt).
                if amount is not None and (best is None or (confidence, index) >= best[:2]):
                    best = (confidence, index, amount)
                break
    if best is not None:
        return best[2], best[0]
    # No labelled total: the largest amount with paise, which is usually the total.
    with_paise = [
        _money(m.group(1), m.group(2))
        for line in lines
        if not _TAX_PART.search(line)
        for m in _AMOUNT.finditer(line)
        if m.group(2) and len(m.group(2)) == 2
    ]
    values = [value for value in with_paise if value is not None]
    return (max(values), 0.3) if values else (None, 0.0)


def find_tax(lines: list[str], total: Decimal | None) -> Decimal | None:
    tax: Decimal | None = None
    for index, line in enumerate(lines):
        if _TOTAL_TAX.search(line):
            tax = _last_amount(lines, index)
            break
    if tax is None:
        parts: dict[str, Decimal] = {}
        for line in lines:
            match, found = _TAX_PART.search(line), amounts_in(line)
            if match and found:
                parts.setdefault(re.sub(r"\s", "", match.group(1)).lower(), found[-1])
        # Within a state, CGST and SGST are always equal: if they differ, one was misread,
        # and no tax is better than a wrong one.
        if "cgst" in parts and "sgst" in parts and parts["cgst"] != parts["sgst"]:
            return None
        tax = sum(parts.values(), Decimal(0)) if parts else None
    if tax is not None and total is not None and tax >= total:
        return None
    return tax


def find_merchant(lines: list[str]) -> str | None:
    """The first line near the top that reads like a name, not a heading or an address."""
    for line in lines[:8]:
        cleaned = re.sub(r"\s+", " ", line).strip(" .,:;-*=#|_~'\"")
        letters = sum(character.isalpha() for character in cleaned)
        if letters < 3 or letters < len(cleaned) * 0.5:
            continue
        if _HEADER_WORDS.search(cleaned) or UPI_ID_MASK in cleaned or PHONE_MASK in cleaned:
            continue
        return cleaned[:MERCHANT_MAX_LENGTH]
    return None


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def parse_receipt(text: str, today: date) -> dict[str, Any]:
    text = rupee_from_yen(text)
    lines = _lines(text)
    total, total_confidence = find_total(lines)
    tax = find_tax(lines, total)
    found_date, date_confidence = find_date(text, today)
    merchant = find_merchant(lines)
    return {
        "merchant": merchant,
        "date": found_date.isoformat() if found_date else None,
        "total": _text(total),
        "tax": _text(tax),
        "currency": "INR" if _RUPEE.search(text) or "gst" in text.lower() else None,
        "confidence": {
            "merchant": 0.6 if merchant else 0.0,
            "date": date_confidence,
            "total": total_confidence,
        },
        "warnings": [] if lines else ["no_text_found"],
    }


# --- UPI payment screenshots (T-519) -------------------------------------------------------

_APPS = (
    ("gpay", re.compile(r"google\s*pay|\bg\s?pay\b", re.I)),
    ("phonepe", re.compile(r"phone\s*pe", re.I)),
    ("paytm", re.compile(r"paytm", re.I)),
    ("bhim", re.compile(r"\bbhim\b", re.I)),
)
_FAILED = re.compile(r"\b(failed|declined|unsuccessful|not\s+successful|cancelled)\b", re.I)
_PENDING = re.compile(r"\b(pending|processing|in\s+progress|awaiting)\b", re.I)
_SUCCESS = re.compile(
    r"\b(successful(?:ly)?|success|completed|paid|sent|received|money\s+sent)\b", re.I
)
_UTR = re.compile(
    r"(?:\butr\b|upi\s*(?:ref(?:erence)?|transaction|txn)\.?\s*(?:no|id|number)?)\.?[\s:#.-]*"
    r"(\d{12})(?!\d)",
    re.IGNORECASE,
)
_TWELVE_DIGITS = re.compile(r"(?<![\d+])(\d{12})(?!\d)")
_PAYEE_LABEL = re.compile(
    r"^(?:paid\s+(?:successfully\s+)?to|sent\s+to|payment\s+to|money\s+sent\s+to|to)\b[:\s]*(.*)$",
    re.IGNORECASE,
)
_UPI_MARKERS = re.compile(r"\bupi\b|\butr\b|upi\s*ref", re.IGNORECASE)
_AMOUNT_ONLY_LINE = re.compile(r"^\W{0,3}\s*(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d{1,2}))?\s*$")
# GPay's "Paid to <name>" screen names the payee's bank account holder on a later line:
# "Banking name: <name>". OCR often puts an icon or noise in front of it ("@ Banking name").
_PAID_TO_LINE = re.compile(r"^\W*paid\s+to\b", re.IGNORECASE)
_BANKING_NAME = re.compile(r"^\W*banking\s*name\s*[:;]?\s*(.*)$", re.IGNORECASE)
# Tesseract's English model has no ₹ and often reads it as ¥. Next to Indian UPI wording,
# a ¥ in front of an amount is a rupee sign.
_YEN_BEFORE_AMOUNT = re.compile(r"¥\s*(?=\d)")
_INDIAN_UPI_CUES = re.compile(r"paid\s+to|banking\s*name|\bupi\b", re.IGNORECASE)
# On a UPI screen the ₹ also comes out as % straight before the digits ("%95 sent to").
# A real percentage follows its number ("5%"), so a % after a digit is left alone.
_MISREAD_RUPEE_ON_UPI_SCREEN = re.compile(r"¥\s*(?=\d)|(?<![\d.])%(?=\d)")
# OCR can drop the space after an amount: "₹95sent to <name>".
_AMOUNT_GLUED_TO_WORD = re.compile(r"\s*(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d{1,2}))?(?=[A-Za-z])")
# OCR noise around a name: icons read as @ © ® • and the like, a final initial read as $.
_NAME_EDGE_NOISE = " .,:;-|_~*'\"$@©®•#&%¥!?()[]{}<>^`"


def rupee_from_yen(text: str) -> str:
    return _YEN_BEFORE_AMOUNT.sub("₹", text) if _INDIAN_UPI_CUES.search(text) else text


def detect_payment_app(text: str) -> str | None:
    return next((name for name, pattern in _APPS if pattern.search(text)), None)


def _paid_to_then_banking_name(lines: list[str]) -> bool:
    for index, line in enumerate(lines):
        if _PAID_TO_LINE.match(line):
            return any(_BANKING_NAME.match(later) for later in lines[index + 1 :])
    return False


def _amount_then_paid_to(lines: list[str]) -> bool:
    """GPay's "Paid to" screen puts the amount alone on the line straight above "Paid to"."""
    return any(
        _PAID_TO_LINE.match(line) and _AMOUNT_ONLY_LINE.match(lines[index - 1])
        for index, line in enumerate(lines)
        if index > 0
    )


def looks_like_upi_screenshot(text: str) -> bool:
    """A UPI marker plus a payment app's name or a payment word; or GPay's "Paid to" screen,
    which a cropped screenshot shows without any UTR: "Paid to" right under the amount, or
    followed by its "Banking name:" line (OCR can miss either one)."""
    lines = _lines(text)
    if _paid_to_then_banking_name(lines) or _amount_then_paid_to(lines):
        return True
    if not _UPI_MARKERS.search(text):
        return False
    return detect_payment_app(text) is not None or bool(re.search(r"paid|sent to", text, re.I))


def payment_status(text: str) -> str:
    if _FAILED.search(text):
        return "failed"
    if _PENDING.search(text):
        return "pending"
    if _SUCCESS.search(text):
        return "success"
    return "unknown"


def find_upi_reference(text: str) -> str | None:
    match = _UTR.search(text)
    if match:
        return match.group(1)
    candidates = _TWELVE_DIGITS.findall(text)
    return candidates[0] if len(candidates) == 1 else None


def _clean_name(value: str) -> str | None:
    cleaned = value
    for mask in (PARTIAL_PHONE_MASK, UPI_ID_MASK, PHONE_MASK):
        cleaned = cleaned.replace(mask, "")
    cleaned = re.sub(r"(?i)\bupi\s*id\b.*$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(_NAME_EDGE_NOISE)
    letters = sum(character.isalpha() for character in cleaned)
    return cleaned[:MERCHANT_MAX_LENGTH] if letters >= 2 else None


def find_payee(lines: list[str]) -> str | None:
    """The "Banking name:" if shown (the account holder, read reliably), else the name
    after "Paid to" / "To"."""
    for line in lines:
        match = _BANKING_NAME.match(line)
        if match and (name := _clean_name(match.group(1))):
            return name
    for index, line in enumerate(lines):
        match = _PAYEE_LABEL.match(line)
        if not match:
            continue
        if name := _clean_name(match.group(1)):
            return name
        if index + 1 < len(lines) and (name := _clean_name(lines[index + 1])):
            return name
    return None


def _amount_after_rupee(line: str) -> Decimal | None:
    rupee = _RUPEE.search(line)
    if not rupee:
        return None
    rest = line[rupee.end() :]
    glued = _AMOUNT_GLUED_TO_WORD.match(rest)
    if glued:
        return _money(glued.group(1), glued.group(2))
    found = amounts_in(rest)
    return found[0] if found else None


def find_upi_amount(lines: Iterable[str]) -> Decimal | None:
    """The amount shown with a rupee sign, or else a line that is only an amount.

    The rupee sign comes first because OCR can read GPay's large "₹95" as "295": the
    smaller "₹95 sent to ..." line further down is the one to trust.
    """
    lines = list(lines)
    for line in lines:
        if (value := _amount_after_rupee(line)) is not None:
            return value
    for line in lines:
        match = _AMOUNT_ONLY_LINE.match(line)
        if match and (value := _money(match.group(1), match.group(2))) is not None:
            return value
    return None


def parse_upi_screenshot(text: str, today: date) -> dict[str, Any]:
    text = _MISREAD_RUPEE_ON_UPI_SCREEN.sub("₹", text)
    lines = _lines(text)
    amount = find_upi_amount(lines)
    found_date, date_confidence = find_date(text, today)
    found_time = find_time(text)
    status = payment_status(text)
    payee = find_payee(lines)
    warnings = []
    if status in ("failed", "pending"):
        # Shown to the user, never pre-filled as an expense (API_DOCUMENTATION.md §3.15).
        warnings.append(f"payment_{status}")
    if not lines:
        warnings.append("no_text_found")
    paid_at = (
        datetime.combine(found_date, found_time).isoformat(timespec="minutes")
        if found_date and found_time
        else None
    )
    return {
        "payee_name": payee,
        "amount": _text(amount),
        "date": found_date.isoformat() if found_date else None,
        "paid_at": paid_at,
        "upi_reference": find_upi_reference(text),
        "payment_app": detect_payment_app(text),
        "payment_status": status,
        "currency": "INR",
        "confidence": {
            "payee_name": 0.7 if payee else 0.0,
            "amount": 0.8 if amount is not None else 0.0,
            "date": date_confidence,
        },
        "warnings": warnings,
    }
