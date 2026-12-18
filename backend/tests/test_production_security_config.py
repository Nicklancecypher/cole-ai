import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def build_settings(**overrides):
    values = {
        "owner_api_token": SecretStr("a" * 43),
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_development_uses_local_frontend_origins_by_default():
    configured = build_settings()

    assert configured.parsed_cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_configured_cors_origins_are_parsed():
    configured = build_settings(
        cors_origins=(
            "https://cole.example.com, "
            "https://admin.example.com/"
        )
    )

    assert configured.parsed_cors_origins == [
        "https://cole.example.com",
        "https://admin.example.com",
    ]


def test_configured_allowed_hosts_are_parsed():
    configured = build_settings(
        allowed_hosts="api.example.com,api.internal.example.com"
    )

    assert configured.parsed_allowed_hosts == [
        "api.example.com",
        "api.internal.example.com",
    ]


def test_production_requires_explicit_cors_origins():
    with pytest.raises(ValidationError):
        build_settings(
            environment="production",
            allowed_hosts="api.example.com",
        )


def test_production_requires_explicit_allowed_hosts():
    with pytest.raises(ValidationError):
        build_settings(
            environment="production",
            cors_origins="https://cole.example.com",
        )


def test_production_accepts_explicit_security_configuration():
    configured = build_settings(
        environment="production",
        cors_origins="https://cole.example.com",
        allowed_hosts="api.example.com",
    )

    assert configured.is_production is True
    assert configured.parsed_cors_origins == [
        "https://cole.example.com"
    ]
    assert configured.parsed_allowed_hosts == [
        "api.example.com"
    ]


def test_production_does_not_fall_back_to_local_cors_origins():
    configured = build_settings(
        environment="production",
        cors_origins="https://cole.example.com",
        allowed_hosts="api.example.com",
    )

    assert "http://localhost:5173" not in (
        configured.parsed_cors_origins
    )


def test_invalid_environment_is_rejected():
    with pytest.raises(ValidationError):
        build_settings(environment="staging")


@pytest.mark.parametrize(
    "cors_origins",
    [
        "*",
        "https://*.example.com",
    ],
)
def test_production_rejects_wildcard_cors_origins(cors_origins):
    with pytest.raises(ValidationError):
        build_settings(
            environment="production",
            cors_origins=cors_origins,
            allowed_hosts="api.example.com",
        )


@pytest.mark.parametrize(
    "allowed_hosts",
    [
        "*",
        "*.example.com",
    ],
)
def test_production_rejects_wildcard_allowed_hosts(allowed_hosts):
    with pytest.raises(ValidationError):
        build_settings(
            environment="production",
            cors_origins="https://cole.example.com",
            allowed_hosts=allowed_hosts,
        )
