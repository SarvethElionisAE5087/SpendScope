"""Request and response bodies for /api/v1/auth (docs/API_DOCUMENTATION.md §3.1 to §3.3)."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.legal import has_current_consent
from app.models import User
from app.schemas.common import DisplayName, ShortText

# Basic shape only (name@domain.tld). Ownership is proven by email verification (D-21).
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]
DeviceName = ShortText
# Never stripped: spaces are allowed in passwords. The policy (10-128 characters after
# normalisation, not common) is checked by the service; this limit only bounds the input.
Password = Annotated[str, Field(min_length=1, max_length=256)]


TermsVersion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class AcceptTermsRequest(BaseModel):
    """POST /users/me/terms: accept the current terms and privacy notice (T-407)."""

    model_config = ConfigDict(extra="forbid")

    version: TermsVersion
    confirmed_adult: Literal[True]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(_Request):
    email: Email
    password: Password
    display_name: DisplayName
    device_name: DeviceName | None = None
    # Version of the terms and privacy notice the user accepted; must be the current one.
    accepted_terms_version: TermsVersion
    # The user confirmed being 18 or older (DPDP Act 2023 §9).
    confirmed_adult: Literal[True]


class LoginRequest(_Request):
    email: Email
    password: Password
    device_name: DeviceName | None = None


class RefreshRequest(_Request):
    refresh_token: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ChangePasswordRequest(_Request):
    current_password: Password
    new_password: Password


class UserRead(BaseModel):
    """The signed-in user. Never includes the password hash."""

    id: uuid.UUID
    email: str
    display_name: str
    email_verified: bool
    onboarding_completed: bool
    # False until the user accepts the current terms and confirms being 18 or older.
    accepted_current_terms: bool
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserRead":
        return cls(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            email_verified=user.email_verified_at is not None,
            onboarding_completed=user.onboarding_completed_at is not None,
            accepted_current_terms=has_current_consent(user),
            created_at=user.created_at,
        )


class TokenPair(BaseModel):
    token_type: Literal["Bearer"] = "Bearer"  # noqa: S105  (scheme name, not a secret)
    access_token: str
    # Seconds until the access token expires.
    expires_in: int
    refresh_token: str
    # Seconds until the refresh token expires.
    refresh_expires_in: int


class AuthResponse(BaseModel):
    user: UserRead
    tokens: TokenPair
