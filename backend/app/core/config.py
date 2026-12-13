"""Application settings, managed exclusively by pydantic-settings.

Every runtime value (database URL, JWT secret, CORS origins) is read from
environment variables / the local `.env` file so that no secret is ever
hard-coded into the source tree (AGENTS.md guardrail #1).
"""

import json
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    EnvSettingsSource,
    SettingsConfigDict,
)
from pydantic_settings.sources import PydanticBaseSettingsSource

MIN_PRODUCTION_SECRET_LENGTH = 32


class _LenientEnvSettingsSource(EnvSettingsSource):
    """Allow comma-separated strings (e.g. ``CORS_ORIGINS``) in OS env vars."""

    def decode_complex_value(self, field_name: str, field: FieldInfo, value: Any) -> Any:
        try:
            return super().decode_complex_value(field_name, field, value)
        except json.JSONDecodeError:
            if field_name == "CORS_ORIGINS" and isinstance(value, str):
                return value
            raise


class _LenientDotEnvSettingsSource(DotEnvSettingsSource):
    """Allow comma-separated strings (e.g. ``CORS_ORIGINS``) in ``.env`` files."""

    def decode_complex_value(self, field_name: str, field: FieldInfo, value: Any) -> Any:
        try:
            return super().decode_complex_value(field_name, field, value)
        except json.JSONDecodeError:
            if field_name == "CORS_ORIGINS" and isinstance(value, str):
                return value
            raise


class Settings(BaseSettings):
    """Central, typed application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # --- Application ---------------------------------------------------------
    PROJECT_NAME: str = "EcoBite - Smart Meal Management"
    API_V1_STR: str = "/api/v1"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False

    # --- Security / JWT ------------------------------------------------------
    # openssl rand -hex 32
    SECRET_KEY: str = "CHANGE_ME_INSECURE_DEV_SECRET"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # --- Dynamic QR Token (HMAC-SHA256, Guardrail #3) ------------------------
    # Read from environment / .env (falls back to SECRET_KEY when unset).
    QR_SIGNATURE_SECRET: str | None = None
    QR_TOKEN_VALIDITY_MINUTES: int = 60

    # --- VNPay Payment Gateway Configuration ---------------------------------
    VNP_TMN_CODE: str = ""
    VNP_HASH_SECRET: str = ""
    VNP_URL: str = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
    VNP_RETURN_URL: str = ""

    # --- Database (async driver used by the app) ------------------------------
    # Postgres  : postgresql+asyncpg://user:pass@host:5432/db
    # Local dev : sqlite+aiosqlite:///./ecobite.db
    DATABASE_URL: str = "sqlite+aiosqlite:///./ecobite.db"

    # --- Redis (cache & distributed locks; redis:7-alpine in docker-compose) --
    # Never hardcode host/port: everything is env-driven (AGENTS.md guardrail #1).
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_SOCKET_TIMEOUT_SECONDS: float = 2.0
    REDIS_LOCK_TIMEOUT_SECONDS: int = 10

    # --- CORS -----------------------------------------------------------------
    # Accepts either a JSON array or a comma-separated string in .env.
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    # --- Gemini API -----------------------------------------------------------------
    # Primary Gemini API key (paid-tier, production/demo)
    GEMINI_API_KEY: str = ""
    # Paid-tier API use for demo only (fallback)
    GEMINI_DEMO_API: str = ""
    # Free-tier API for testing (fallback)
    GEMINI_TEST_API: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_TIMEOUT_SECONDS: int = Field(default=15, gt=0)
    # Dedicated timeout (seconds) for AI-2 recommendation Gemini calls
    GEMINI_RECOMMENDATION_TIMEOUT_SECONDS: float = Field(default=2.0, gt=0)
    # Flag for using demo key
    GEMINI_USE_DEMO_KEY: bool = False
    # Spec 008: Thinking budget for Quick-Post extraction (0 disables thinking for P95 < 3s;
    # empty/None falls back to model default).
    GEMINI_QUICK_POST_THINKING_BUDGET: int | None = Field(default=0, ge=0)

    @field_validator("QR_SIGNATURE_SECRET", mode="before")
    @classmethod
    def parse_optional_qr_secret(cls, value: object) -> object:
        """Treat blank env value as None so it falls back to SECRET_KEY."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("GEMINI_MODEL", mode="before")
    @classmethod
    def parse_optional_gemini_model(cls, value: object) -> object:
        """Keep default Gemini model when env var is blank."""
        if isinstance(value, str) and not value.strip():
            return "gemini-2.5-flash"
        return value

    @field_validator("GEMINI_USE_DEMO_KEY", mode="before")
    @classmethod
    def parse_optional_use_demo_key(cls, value: object) -> object:
        """Treat blank env value as False instead of crashing startup."""
        if isinstance(value, str) and not value.strip():
            return False
        return value

    @field_validator("GEMINI_QUICK_POST_THINKING_BUDGET", mode="before")
    @classmethod
    def parse_optional_thinking_budget(cls, value: object) -> object:
        """Allow blank env value to mean None (model default thinking behavior)."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        lenient_env: PydanticBaseSettingsSource = (
            _LenientEnvSettingsSource(
                settings_cls,
                case_sensitive=env_settings.case_sensitive,
                env_prefix=env_settings.env_prefix,
                env_nested_delimiter=env_settings.env_nested_delimiter,
            )
            if isinstance(env_settings, EnvSettingsSource)
            else env_settings
        )
        lenient_dotenv: PydanticBaseSettingsSource = (
            _LenientDotEnvSettingsSource(
                settings_cls,
                env_file=dotenv_settings.env_file,
                env_file_encoding=dotenv_settings.env_file_encoding,
                case_sensitive=dotenv_settings.case_sensitive,
            )
            if isinstance(dotenv_settings, DotEnvSettingsSource)
            else dotenv_settings
        )
        return (init_settings, lenient_env, lenient_dotenv, file_secret_settings)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        """Accept either a JSON array string or 'http://a,http://b' comma-separated string."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return [
                    "http://localhost:3000",
                    "http://localhost:8000",
                    "http://127.0.0.1:8000",
                ]
            if stripped.startswith("["):
                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Enforce secure SECRET_KEY and QR_SIGNATURE_SECRET in production environments."""
        if self.APP_ENV == "production":
            secret = self.SECRET_KEY.strip()
            if not secret or len(secret) < MIN_PRODUCTION_SECRET_LENGTH or "CHANGE_ME" in secret:
                raise ValueError(
                    "SECRET_KEY must be changed in production and be at least "
                    f"{MIN_PRODUCTION_SECRET_LENGTH} characters. "
                    "Generate a secure key with: openssl rand -hex 32"
                )
            if self.QR_SIGNATURE_SECRET is not None:
                qr_secret = self.QR_SIGNATURE_SECRET.strip()
                if (
                    not qr_secret
                    or len(qr_secret) < MIN_PRODUCTION_SECRET_LENGTH
                    or "CHANGE_ME" in qr_secret
                ):
                    raise ValueError(
                        "QR_SIGNATURE_SECRET must be changed in production and be at least "
                        f"{MIN_PRODUCTION_SECRET_LENGTH} characters. "
                        "Generate a secure key with: openssl rand -hex 32"
                    )
        return self

    @property
    def qr_signing_key(self) -> str:
        """Return the HMAC-SHA256 secret key for pickup QR tokens from settings."""
        key = self.SECRET_KEY if self.QR_SIGNATURE_SECRET is None else self.QR_SIGNATURE_SECRET
        if not key or not key.strip():
            raise ValueError("QR signing secret must be configured and non-empty")
        return key

    @property
    def sync_database_url(self) -> str:
        """Synchronous database URL for Alembic migrations (sync drivers only)."""
        url = self.DATABASE_URL
        if url.startswith("postgresql+asyncpg"):
            return url.replace("postgresql+asyncpg", "postgresql+psycopg2", 1)
        if url.startswith("sqlite+aiosqlite"):
            return url.replace("sqlite+aiosqlite", "sqlite", 1)
        return url

    @property
    def gemini_key(self) -> str:
        """Return the active Gemini API key.

        Resolution order:
          1. ``GEMINI_API_KEY`` (primary, non-empty, non-placeholder)
          2. ``GEMINI_DEMO_API`` when ``GEMINI_USE_DEMO_KEY=True``
          3. ``GEMINI_TEST_API`` (free-tier, testing)

        Raises ``ValueError`` when no usable key is configured so callers can
        degrade gracefully to deterministic fallback instead of crashing.
        """
        # 1. Primary key — must be non-empty and not a placeholder.
        primary = (self.GEMINI_API_KEY or "").strip()
        if primary and "your_gemini_api_key" not in primary.casefold():
            return primary
        # 2. Demo key (paid-tier) when explicitly opted in.
        if self.GEMINI_USE_DEMO_KEY:
            demo = (self.GEMINI_DEMO_API or "").strip()
            if demo and "your_gemini_api_key" not in demo.casefold():
                return demo
        # 3. Free-tier test key.
        test_key = (self.GEMINI_TEST_API or "").strip()
        if test_key and "your_gemini_api_key" not in test_key.casefold():
            return test_key
        raise ValueError("Gemini API key must be configured and non-empty")

    @property
    def gemini_model(self) -> str:
        """Return the model for Gemini."""
        return self.GEMINI_MODEL

    @property
    def gemini_timeout_seconds(self) -> int:
        """Return the generic Gemini timeout (seconds)."""
        return self.GEMINI_TIMEOUT_SECONDS

    @property
    def gemini_recommendation_timeout_seconds(self) -> float:
        """Return the dedicated timeout (seconds) for AI-2 recommendation calls."""
        return self.GEMINI_RECOMMENDATION_TIMEOUT_SECONDS


settings = Settings()
