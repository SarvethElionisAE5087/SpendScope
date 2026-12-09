from typing import Any

import pytest
from pydantic import ValidationError
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

from app.core.config import PLACEHOLDER_JWT_SECRET, Settings

DB_URL = "postgresql+psycopg://spendscope:hunter2-not-real@localhost:5432/spendscope"
STRONG_SECRET = "x" * 48


class ExplicitSettings(Settings):
    """Settings built only from the arguments given: ignores .env and environment variables."""

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings,)


def make_settings(**overrides: Any) -> Settings:
    # Production also requires an encrypted database connection (T-404).
    url = DB_URL + "?sslmode=require" if overrides.get("environment") == "production" else DB_URL
    values = {"database_url": url, "jwt_secret": PLACEHOLDER_JWT_SECRET, **overrides}
    return ExplicitSettings(**values)


def test_defaults_are_for_local_development() -> None:
    settings = make_settings()

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.test_database_url is None


def test_development_accepts_the_placeholder_jwt_secret() -> None:
    assert make_settings(environment="development").jwt_secret.get_secret_value()


@pytest.mark.parametrize("secret", [PLACEHOLDER_JWT_SECRET, "too-short"])
@pytest.mark.parametrize("environment", ["test", "production"])
def test_outside_development_rejects_weak_jwt_secrets(environment: str, secret: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        make_settings(environment=environment, jwt_secret=secret)


def test_production_accepts_a_strong_jwt_secret() -> None:
    assert make_settings(environment="production", jwt_secret=STRONG_SECRET).environment == (
        "production"
    )


def test_database_urls_must_use_the_psycopg_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+psycopg://") as error:
        make_settings(database_url="postgresql://spendscope:hunter2-not-real@localhost/db")

    assert "hunter2" not in str(error.value)


def test_secrets_are_masked_when_printed() -> None:
    settings = make_settings(test_database_url=DB_URL + "_test")

    assert "hunter2" not in repr(settings)
    assert PLACEHOLDER_JWT_SECRET not in repr(settings)


def test_the_ai_assistant_is_off_unless_configured() -> None:
    settings = make_settings()

    assert settings.ai_provider == "none"
    assert settings.ai_daily_question_limit == 30
    assert str(settings.ai_daily_spend_cap_usd) == "2.00"


def test_development_may_use_the_fake_ai_provider() -> None:
    assert make_settings(ai_provider="fake").ai_provider == "fake"


def test_production_refuses_the_fake_ai_provider() -> None:
    with pytest.raises(ValidationError, match="AI_PROVIDER"):
        make_settings(environment="production", jwt_secret=STRONG_SECRET, ai_provider="fake")
