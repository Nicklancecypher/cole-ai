
import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
def test_cors_allows_configured_frontend_origins(origin):
    response = client.get(
        "/health",
        headers={"Origin": origin},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_unconfigured_origin():
    response = client.get(
        "/health",
        headers={"Origin": "https://untrusted.example"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_cors_preflight_allows_owner_authentication_header():
    response = client.options(
        "/owner/verify",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-cole-owner-token",
        },
    )

    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:5173"
    )
    assert (
        "x-cole-owner-token"
        in response.headers["access-control-allow-headers"].lower()
    )


def test_cors_preflight_rejects_unconfigured_origin():
    response = client.options(
        "/owner/verify",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-cole-owner-token",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
