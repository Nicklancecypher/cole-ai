from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


client = TestClient(app)


def test_security_headers_are_present():
    response = client.get("/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert (
        response.headers["referrer-policy"]
        == "strict-origin-when-cross-origin"
    )
    assert "permissions-policy" in response.headers


def test_hsts_is_absent_in_development(monkeypatch):
    monkeypatch.setattr(settings, "environment", "development")

    response = client.get("/health")

    assert "strict-transport-security" not in response.headers


def test_hsts_is_enabled_in_production(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")

    response = client.get("/health")

    assert response.headers["strict-transport-security"] == (
        "max-age=31536000; includeSubDomains"
    )