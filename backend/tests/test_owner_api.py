
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_owner_endpoint_rejects_missing_token():
    response = client.get("/owner/verify")

    assert response.status_code == 401


def test_owner_endpoint_rejects_invalid_token():
    response = client.get(
        "/owner/verify",
        headers={"X-COLE-OWNER-TOKEN": "wrong-token"},
    )

    assert response.status_code == 401


def test_owner_endpoint_accepts_valid_token():
    response = client.get(
        "/owner/verify",
        headers={
            "X-COLE-OWNER-TOKEN": (
                settings.owner_api_token.get_secret_value()
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["authenticated"] is True


def test_health_endpoint_remains_public():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
