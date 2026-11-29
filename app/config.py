from __future__ import annotations

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_VALID_ENVIRONMENTS = frozenset({"development", "testing", "staging", "production"})
_ALLOWED_DB_SCHEMES = (
    "postgresql+asyncpg://",
    "sqlite+aiosqlite://",
    "postgresql://",
)
_WEAK_SECRET_VALUES = frozenset(
    {
        "local-dev-token-change-me",
        "local-dev-secret-change-me",
        "changeme",
        "change-me",
        "secret",
        "password",
        "test-token",
        "test-secret",
    }
)
_MIN_PROD_SECRET_LEN = 24


class Settings(BaseSettings):
    DATABASE_URL: str
    ADMIN_TOKEN: str
    SECRET_KEY: str
    ENVIRONMENT: str = "production"
    CORS_ORIGINS: str = "*"
    MAX_REQUEST_BODY_BYTES: int = Field(default=65_536, ge=1024)
    RATE_LIMIT_ENABLED: bool = True
    WRITE_RATE_LIMIT_PER_MINUTE: int = Field(default=60, ge=1)
    EXPORT_RATE_LIMIT_PER_MINUTE: int = Field(default=20, ge=1)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in _VALID_ENVIRONMENTS:
            allowed = ", ".join(sorted(_VALID_ENVIRONMENTS))
            raise ValueError(f"ENVIRONMENT must be one of: {allowed}")
        return cleaned

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or not cleaned.startswith(_ALLOWED_DB_SCHEMES):
            raise ValueError(
                "DATABASE_URL must start with postgresql+asyncpg://, postgresql://, or sqlite+aiosqlite://"
            )
        return cleaned

    @field_validator("ADMIN_TOKEN", "SECRET_KEY")
    @classmethod
    def validate_non_empty_secret(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Secret configuration value must not be empty")
        return cleaned

    @model_validator(mode="after")
    def validate_production_secrets(self) -> Settings:
        if self.ENVIRONMENT == "production":
            for field_name in ("ADMIN_TOKEN", "SECRET_KEY"):
                secret_val = getattr(self, field_name)
                if (
                    len(secret_val) < _MIN_PROD_SECRET_LEN
                    or secret_val.lower() in _WEAK_SECRET_VALUES
                ):
                    raise ValueError(
                        f"{field_name} must be at least {_MIN_PROD_SECRET_LEN} characters and not a default placeholder in production"
                    )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]
        return origins or ["*"]

    def __repr__(self) -> str:
        return (
            f"Settings(ENVIRONMENT={self.ENVIRONMENT!r}, "
            f"CORS_ORIGINS={self.CORS_ORIGINS!r}, "
            "DATABASE_URL=<redacted>, ADMIN_TOKEN=<redacted>, SECRET_KEY=<redacted>)"
        )

    def __str__(self) -> str:
        return self.__repr__()


settings = Settings()  # type: ignore[call-arg]
