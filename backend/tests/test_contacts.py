
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app



OWNER_HEADERS = {
    "X-COLE-OWNER-TOKEN": (
        settings.owner_api_token.get_secret_value()
    )
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_contacts.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def test_contact_registration_creates_unverified_contact(client):
    response = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Test Contact",
            "phone_number": "+254712345678",
        },
    )

    assert response.status_code == 201

    data = response.json()
    assert data["display_name"] == "Test Contact"
    assert data["relationship"] == "new_contact"
    assert data["owner_verified"] is False


def test_contact_registration_rejects_owner_controlled_fields(client):
    response = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Untrusted Contact",
            "phone_number": "+254712345679",
            "relationship": "inner_circle",
            "owner_verified": True,
        },
    )

    assert response.status_code == 422


def test_contact_registration_rejects_duplicate_phone(client):
    payload = {
        "display_name": "First Contact",
        "phone_number": "+254712345680",
    }

    first = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json=payload,
    )
    second = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_contact_registration_rejects_invalid_phone(client):
    response = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Invalid Contact",
            "phone_number": "not-a-phone",
        },
    )

    assert response.status_code == 422


def test_contact_endpoints_require_owner_authentication(client):
    response = client.get("/contacts")

    assert response.status_code == 401


def test_owner_can_retrieve_registered_contact(client):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Retrieve Me",
            "phone_number": "+254712345681",
        },
    )

    contact_id = created.json()["contact_id"]

    response = client.get(
        f"/contacts/{contact_id}",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["contact_id"] == contact_id


def test_owner_can_classify_contact(client):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Trusted Friend",
            "phone_number": "+254712345682",
        },
    )

    contact_id = created.json()["contact_id"]

    response = client.patch(
        f"/contacts/{contact_id}/classification",
        headers=OWNER_HEADERS,
        json={"relationship": "friend"},
    )

    assert response.status_code == 200
    assert response.json()["relationship"] == "friend"
    assert response.json()["owner_verified"] is True


def test_no_contact_policy_is_preserved(client):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Restricted Contact",
            "phone_number": "+254712345683",
        },
    )

    contact_id = created.json()["contact_id"]

    classified = client.patch(
        f"/contacts/{contact_id}/classification",
        headers=OWNER_HEADERS,
        json={"relationship": "no_contact"},
    )

    assert classified.status_code == 200

    decision = client.get(
        f"/contacts/{contact_id}/decision",
        headers=OWNER_HEADERS,
    )

    assert decision.status_code == 200
    assert decision.json()["engagement_allowed"] is False
    assert decision.json()["automatic_response_allowed"] is False
    assert decision.json()["owner_review_required"] is True


def test_missing_contact_returns_404(client):
    response = client.get(
        "/contacts/nonexistent-contact",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 404

@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        (
            "POST",
            "/contacts",
            {
                "display_name": "Unauthorized Contact",
                "phone_number": "+254712345684",
            },
        ),
        (
            "PATCH",
            "/contacts/test-id/classification",
            {"relationship": "friend"},
        ),
    ],
)
def test_contact_write_endpoints_require_owner_authentication(
    client,
    method,
    path,
    payload,
):
    response = client.request(
        method,
        path,
        json=payload,
    )

    assert response.status_code == 401
