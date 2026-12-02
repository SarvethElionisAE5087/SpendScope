"""Field types and validators shared by request schemas (docs/SECURITY.md §7)."""

import re
import unicodedata
from collections.abc import Callable
from datetime import UTC, date, datetime
from functools import cache
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, StringConstraints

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
