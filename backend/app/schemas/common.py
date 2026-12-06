"""Field types and validators shared by request and response schemas (docs/SECURITY.md §7)."""

import re
import unicodedata
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import cache
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, BeforeValidator, Field, PlainSerializer, StringConstraints

# Line breaks and tabs are allowed in multi-line text; other control characters are not.
_MULTILINE_ALLOWED = {"\n", "\r", "\t"}


def reject_control_characters(value: str) -> str:
    if any(unicodedata.category(character) == "Cc" for character in value):
        raise ValueError("must not contain control characters")
    return value


def _reject_control_characters_except_line_breaks(value: str) -> str:
    if any(
        unicodedata.category(character) == "Cc" and character not in _MULTILINE_ALLOWED
        for character in value
    ):
        raise ValueError("must not contain control characters")
    return value


@cache
def _time_zone_names() -> frozenset[str]:
    return frozenset(available_timezones())


def _known_time_zone(value: str) -> str:
    if value not in _time_zone_names():
        raise ValueError("must be an IANA time zone name, for example Asia/Kolkata")
    return value


def _upper_case_code(length: int, example: str) -> Callable[[str], str]:
    """Upper-case the code, then check it is `length` letters A-Z.

    Done in this order on purpose: StringConstraints checks its pattern before applying
    to_upper, which would reject lower-case input such as "inr".
    """
    pattern = re.compile(f"[A-Z]{{{length}}}")

    def validate(value: str) -> str:
        code = value.upper()
        # isascii: some non-ASCII letters upper-case to A-Z (dotless i, U+0131, becomes "I").
        if not value.isascii() or not pattern.fullmatch(code):
            raise ValueError(f"must be {length} letters, for example {example}")
        return code

    return validate


def _hex_color(value: str) -> str:
    """Upper-case "#rrggbb"; only ASCII hex digits (see _upper_case_code for why ASCII)."""
    color = value.upper()
    if not value.isascii() or not re.fullmatch(r"#[0-9A-F]{6}", color):
        raise ValueError("must be a colour like #4CAF50")
    return color


_PLAIN_DECIMAL = re.compile(r"-?\d+(\.\d+)?")


def _decimal_string(value: object) -> object:
    """Money arrives as a decimal string such as "1250.50", never a JSON number.

    A JSON number would be read as a binary float first (0.1 + 0.2 != 0.3), so the API
    accepts strings only (docs/API_DOCUMENTATION.md §1), written as plain digits: "1e3",
    "NaN" or "1,000" are refused (found by the T-403 checklist test).
    """
    if not isinstance(value, str) or not _PLAIN_DECIMAL.fullmatch(value.strip()):
        raise ValueError('must be a decimal string such as "1250.50"')
    return value


def _plausible_birth_date(value: date) -> date:
    if not date(1900, 1, 1) <= value <= datetime.now(UTC).date():
        raise ValueError("must be a past date after 1900-01-01")
    return value


# Single-line text such as names: trimmed, 1-100 characters, no control characters.
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(reject_control_characters),
]
DisplayName = ShortText
# Free text that may span lines: trimmed, at most 1000 characters.
LongText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(_reject_control_characters_except_line_breaks),
]
# ISO 4217 code such as INR (format only; a full code list arrives with multi-currency, F-41).
CurrencyCode = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_upper_case_code(3, "INR"))
]
# ISO 3166-1 alpha-2 code such as IN.
CountryCode = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_upper_case_code(2, "IN"))
]
# IANA time zone name such as Asia/Kolkata.
TimeZoneName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
    AfterValidator(_known_time_zone),
]
# BCP 47 language tag such as en-IN, hi-IN or zh-Hans-CN.
LocaleTag = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=16,
        pattern=r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?$",
    ),
]
BirthDate = Annotated[date, AfterValidator(_plausible_birth_date)]

# Category names (docs/DATABASE.md §4.6): trimmed, 1-60 characters, no control characters.
CategoryName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=60),
    AfterValidator(reject_control_characters),
]
# A Material icon name such as "restaurant"; the app maps names to icons.
IconName = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z][a-z0-9_]{0,39}$")
]
# "#RRGGBB", stored in upper case.
HexColor = Annotated[str, StringConstraints(strip_whitespace=True), AfterValidator(_hex_color)]

# Largest amount accepted in the MVP (docs/API_DOCUMENTATION.md §3.6).
MAX_AMOUNT = Decimal("999999999999.99")
# A positive amount of money in a request: a decimal string with at most 2 decimals.
MoneyInput = Annotated[
    Decimal,
    BeforeValidator(_decimal_string),
    Field(gt=0, le=MAX_AMOUNT, decimal_places=2),
]
# An amount of money in a response: always a string with 2 decimals, such as "1250.50".
MoneyOutput = Annotated[Decimal, PlainSerializer(lambda value: f"{value:.2f}", return_type=str)]

# Free text that may span lines, up to 500 characters (transaction notes).
NoteText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(_reject_control_characters_except_line_breaks),
]


def _not_zero(value: Decimal) -> Decimal:
    if value == 0:
        raise ValueError("must not be zero")
    return value


# An amount that may be negative (a withdrawal), never zero: a decimal string with at most
# 2 decimals, within the MVP limit either way.
SignedMoneyInput = Annotated[
    Decimal,
    BeforeValidator(_decimal_string),
    Field(ge=-MAX_AMOUNT, le=MAX_AMOUNT, decimal_places=2),
    AfterValidator(_not_zero),
]
