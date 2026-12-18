from pathlib import Path

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]

DEVELOPMENT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    owner_api_token: SecretStr
    database_path: Path = BACKEND_DIR / "data" / "cole_ai.db"
    database_url: SecretStr | None = None

    environment: str = "development"
    cors_origins: str = ""
    allowed_hosts: str = ""

    # WhatsApp Cloud API webhook configuration.
    whatsapp_verify_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None

    @field_validator("owner_api_token")
    @classmethod
    def validate_owner_api_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()

        if len(token) < 32:
            raise ValueError(
                "COLE_OWNER_API_TOKEN must contain at least 32 characters."
            )

        if token.casefold() == "replace-with-a-secure-random-token":
            raise ValueError(
                "COLE_OWNER_API_TOKEN must not use the example placeholder."
            )

        return value

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.strip().casefold()

        if normalized not in {"development", "production", "test"}:
            raise ValueError(
                "COLE_ENVIRONMENT must be development, production, or test."
            )

        return normalized

    @model_validator(mode="after")
    def validate_production_configuration(self):
        if self.environment == "production":
            if not self.parsed_cors_origins:
                raise ValueError(
                    "COLE_CORS_ORIGINS must be configured in production."
                )

            if not self.parsed_allowed_hosts:
                raise ValueError(
                    "COLE_ALLOWED_HOSTS must be configured in production."
                )

            if any("*" in origin for origin in self.parsed_cors_origins):
                raise ValueError(
                    "COLE_CORS_ORIGINS must not contain wildcard origins."
                )

            if any("*" in host for host in self.parsed_allowed_hosts):
                raise ValueError(
                    "COLE_ALLOWED_HOSTS must not contain wildcard hosts."
                )

        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def parsed_cors_origins(self) -> list[str]:
        configured = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

        if configured:
            return configured

        if self.environment == "production":
            return []

        return list(DEVELOPMENT_CORS_ORIGINS)

    @property
    def parsed_allowed_hosts(self) -> list[str]:
        return [
            host.strip()
            for host in self.allowed_hosts.split(",")
            if host.strip()
        ]

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_prefix="COLE_",
        extra="ignore",
    )


settings = Settings()
