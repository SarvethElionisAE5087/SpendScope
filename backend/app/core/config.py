"""Application settings, read from environment variables and the repository's .env file.

Environment variables take precedence over .env. Secrets are SecretStr so they are masked
if settings are ever printed or logged (docs/SECURITY.md §6).
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root, where .env and .env.example live.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"

# The .env.example placeholder, which must be rejected outside development. Not a real secret.
PLACEHOLDER_JWT_SECRET = "replace_with_a_long_random_secret"  # noqa: S105
MIN_JWT_SECRET_BYTES = 32
DATABASE_URL_PREFIX = "postgresql+psycopg://"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        # .env also holds keys for later features (AI, email); ignore them until used.
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr
    test_database_url: SecretStr | None = None
    jwt_secret: SecretStr

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _require_psycopg_driver(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith(DATABASE_URL_PREFIX):
            raise ValueError(f"must start with {DATABASE_URL_PREFIX}")
        return value

    @model_validator(mode="after")
    def _refuse_unsafe_secrets_outside_development(self) -> Self:
        if self.environment != "development":
            secret = self.jwt_secret.get_secret_value()
            if secret == PLACEHOLDER_JWT_SECRET or len(secret.encode()) < MIN_JWT_SECRET_BYTES:
                raise ValueError(
                    "JWT_SECRET must be a random value of at least "
                    f"{MIN_JWT_SECRET_BYTES} bytes outside development"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Load settings once per process. Required values come from the environment or .env."""
    return Settings()
