
import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def build_settings(token: str) -> Settings:
    return Settings(
        _env_file=None,
        owner_api_token=SecretStr(token),
    )


def test_settings_accepts_owner_token_with_32_characters():
    configured = build_settings("a" * 32)

    assert configured.owner_api_token.get_secret_value() == "a" * 32


def test_settings_accepts_longer_owner_token():
    configured = build_settings("a" * 43)

    assert len(configured.owner_api_token.get_secret_value()) == 43


def test_settings_rejects_owner_token_shorter_than_32_characters():
    with pytest.raises(ValidationError):
        build_settings("a" * 31)


def test_settings_rejects_example_placeholder():
    with pytest.raises(ValidationError):
        build_settings("replace-with-a-secure-random-token")


def test_settings_rejects_placeholder_case_insensitively():
    with pytest.raises(ValidationError):
        build_settings("REPLACE-WITH-A-SECURE-RANDOM-TOKEN")


def test_settings_requires_owner_token(monkeypatch):
    monkeypatch.delenv("COLE_OWNER_API_TOKEN", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

def test_settings_database_url_is_optional():
    configured = build_settings("a" * 32)

    assert configured.database_url is None


def test_settings_accepts_database_url_as_secret():
    configured = build_settings("a" * 32)

    configured = Settings(
        _env_file=None,
        owner_api_token=SecretStr("a" * 32),
        database_url=SecretStr(
            "postgresql+psycopg://user:password@localhost/cole_ai"
        ),
    )

    assert configured.database_url.get_secret_value().startswith(
        "postgresql+psycopg://"
    )


def test_settings_database_url_is_masked():
    configured = Settings(
        _env_file=None,
        owner_api_token=SecretStr("a" * 32),
        database_url=SecretStr(
            "postgresql+psycopg://user:password@localhost/cole_ai"
        ),
    )

    assert "password" not in str(configured.database_url)
