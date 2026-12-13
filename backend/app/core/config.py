"""Application settings, read from environment variables and the repository's .env file.

Environment variables take precedence over .env. Secrets are SecretStr so they are masked
if settings are ever printed or logged (docs/SECURITY.md §6).
"""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import parse_qs, urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root, where .env and .env.example live.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
# backend/var/files: receipt images in development (git-ignored).
DEFAULT_FILE_STORE_DIR = Path(__file__).resolve().parents[2] / "var" / "files"

# The .env.example placeholder, which must be rejected outside development. Not a real secret.
PLACEHOLDER_JWT_SECRET = "replace_with_a_long_random_secret"  # noqa: S105
PLACEHOLDER_AI_API_KEY = "replace_me"
MIN_JWT_SECRET_BYTES = 32
DATABASE_URL_PREFIX = "postgresql+psycopg://"


def _requires_tls(url: SecretStr) -> bool:
    query = parse_qs(urlsplit(url.get_secret_value()).query)
    return query.get("sslmode", [""])[0] in {"require", "verify-ca", "verify-full"}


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
    # Reverse proxies in front of the API that append the client's address to
    # X-Forwarded-For (T-404). 0: clients connect directly. 1: one proxy, such as
    # Azure Container Apps ingress; the client is the last address it appended.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=3)
    # Where uploaded receipt images are kept (T-508). Never inside a folder a web server
    # publishes; images are served only through authenticated endpoints.
    file_store_dir: Path = DEFAULT_FILE_STORE_DIR
    # Reading receipts (D-09): Tesseract on this server, or "none" to switch scanning off
    # (receipts are then stored and marked failed, and the user types the details).
    ocr_provider: Literal["tesseract", "none"] = "tesseract"
    # The program to run: on PATH, or a full path such as
    # C:/Program Files/Tesseract-OCR/tesseract.exe on Windows.
    tesseract_cmd: str = "tesseract"
    # Tesseract language packs, joined with "+", for example "eng+hin".
    tesseract_languages: str = Field(default="eng", pattern=r"^[a-z_]{3,10}(\+[a-z_]{3,10})*$")
    # The AI assistant (M5B). "gemini" is the real provider (D-10), Google's Gemini
    # Developer API. "fake" answers with a fixed text, for development only; "none" switches
    # the assistant off.
    ai_provider: Literal["none", "fake", "gemini"] = "none"
    # The one model every question uses (D-26), as the provider names it, such as
    # gemini-3.5-flash-lite. It becomes part of the request's URL.
    ai_model: str = Field(default="fake-small", pattern=r"^[A-Za-z0-9._-]{1,60}$")
    # The provider's key (from Google AI Studio). Only the backend holds it (SECURITY.md §10.1).
    ai_api_key: SecretStr | None = None
    # Limits (D-29): questions per user per local day, and a spending cap in US$ per UTC day
    # for all users together. A cap of 0 turns the assistant off for everyone.
    ai_daily_question_limit: int = Field(default=30, ge=0, le=1000)
    ai_daily_spend_cap_usd: Decimal = Field(default=Decimal("2.00"), ge=0, le=1000)
    # The provider's prices in US$ per million tokens, to count spending against the cap.
    ai_input_usd_per_mtok: Decimal = Field(default=Decimal(0), ge=0, le=1000)
    ai_output_usd_per_mtok: Decimal = Field(default=Decimal(0), ge=0, le=1000)

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _require_psycopg_driver(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not value.get_secret_value().startswith(DATABASE_URL_PREFIX):
            raise ValueError(f"must start with {DATABASE_URL_PREFIX}")
        return value

    @model_validator(mode="after")
    def _require_a_complete_ai_provider(self) -> Self:
        if self.ai_provider != "gemini":
            return self
        key = self.ai_api_key.get_secret_value() if self.ai_api_key else ""
        if not key or key == PLACEHOLDER_AI_API_KEY:
            raise ValueError("AI_PROVIDER=gemini needs AI_API_KEY")
        # Prices of 0 mean the free tier, which Google's terms say must not receive personal
        # information, and with which the spending cap (D-29) counts nothing (D-10).
        free_tier = self.ai_input_usd_per_mtok <= 0 or self.ai_output_usd_per_mtok <= 0
        if free_tier and self.environment == "production":
            raise ValueError(
                "AI_PROVIDER=gemini in production needs the paid tier and its prices in "
                "AI_INPUT_USD_PER_MTOK and AI_OUTPUT_USD_PER_MTOK: Google's terms forbid sending "
                "personal information to the free tier (D-10)"
            )
        return self

    @model_validator(mode="after")
    def _refuse_unsafe_secrets_outside_development(self) -> Self:
        if self.environment == "production" and not _requires_tls(self.database_url):
            raise ValueError(
                "DATABASE_URL must require TLS in production (add ?sslmode=require or verify-full)"
            )
        if self.environment == "production" and self.ai_provider == "fake":
            raise ValueError("AI_PROVIDER=fake is for development; use none in production")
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
