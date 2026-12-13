
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    owner_api_token: SecretStr
    database_path: Path = BACKEND_DIR / "data" / "cole_ai.db"

    # WhatsApp Cloud API webhook configuration.
    whatsapp_verify_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None

    @field_validator("owner_api_token")
    @classmethod
    def validate_owner_api_token(cls, value: SecretStr) -> SecretStr:
        """Reject weak or unconfigured owner credentials."""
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

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_prefix="COLE_",
        extra="ignore",
    )


settings = Settings()
