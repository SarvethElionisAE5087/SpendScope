"""Request and response bodies for /api/v1/users/me (docs/API_DOCUMENTATION.md §3.4, §3.5)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.legal import has_current_ai_consent
from app.models import User, UserFinancialProfile
from app.schemas.auth import UserRead
from app.schemas.common import (
    BirthDate,
    CountryCode,
    CurrencyCode,
    DisplayName,
    LocaleTag,
    LongText,
    ShortText,
    TimeZoneName,
)

EmploymentType = Literal["salaried", "self_employed", "student", "retired", "other"]


class ProfileRead(BaseModel):
    """The financial profile. All personal fields are optional (decision D-20)."""

    base_currency: str
    time_zone: str
    locale: str
    first_name: str | None
    last_name: str | None
    date_of_birth: date | None
    country_code: str | None
    occupation: str | None
    employment_type: str | None
    household_size: int | None
    dependents: int | None
    financial_goals_note: str | None
    ai_assistant_enabled: bool

    @classmethod
    def from_profile(cls, profile: UserFinancialProfile) -> "ProfileRead":
        return cls(
            base_currency=profile.base_currency,
            time_zone=profile.time_zone,
            locale=profile.locale,
            first_name=profile.first_name,
            last_name=profile.last_name,
            date_of_birth=profile.date_of_birth,
            country_code=profile.country_code,
            occupation=profile.occupation,
            employment_type=profile.employment_type,
            household_size=profile.household_size,
            dependents=profile.dependents,
            financial_goals_note=profile.financial_goals_note,
            # False too when the user agreed to an older AI consent text than the current one.
            ai_assistant_enabled=has_current_ai_consent(profile),
        )


class MeRead(UserRead):
    """The signed-in account with its profile and onboarding state."""

    profile: ProfileRead

    @classmethod
    def from_user_and_profile(cls, user: User, profile: UserFinancialProfile) -> "MeRead":
        return cls(
            **UserRead.from_user(user).model_dump(), profile=ProfileRead.from_profile(profile)
        )


class MeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: DisplayName


class ProfileUpdate(BaseModel):
    """Partial update: only fields present in the request change.

    Sending `null` clears an optional field. Currency, time zone and locale can be changed
    but not cleared. The AI assistant setting is not part of the profile update: it needs
    its own consent flow (docs/SECURITY.md §10), so sending it is rejected.
    """

    model_config = ConfigDict(extra="forbid")

    base_currency: CurrencyCode | None = None
    time_zone: TimeZoneName | None = None
    locale: LocaleTag | None = None
    first_name: ShortText | None = None
    last_name: ShortText | None = None
    date_of_birth: BirthDate | None = None
    country_code: CountryCode | None = None
    occupation: ShortText | None = None
    employment_type: EmploymentType | None = None
    household_size: Annotated[int, Field(ge=1, le=50)] | None = None
    dependents: Annotated[int, Field(ge=0, le=50)] | None = None
    financial_goals_note: LongText | None = None

    @field_validator("base_currency", "time_zone", "locale")
    @classmethod
    def _cannot_be_cleared(cls, value: str | None) -> str | None:
        # Runs only for fields present in the request, so omitting them is fine.
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value
