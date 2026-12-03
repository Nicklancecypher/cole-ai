import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings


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
        tmp_path / "test_personality.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def create_classified_contact(client, relationship):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Policy Integration Test",
            "phone_number": "+254700123456",
        },
    )

    assert created.status_code == 201
    contact_id = created.json()["contact_id"]

    classified = client.patch(
        f"/contacts/{contact_id}/classification",
        headers=OWNER_HEADERS,
        json={"relationship": relationship},
    )

    assert classified.status_code == 200

    return contact_id


def test_personality_endpoint_requires_owner_authentication(client):
    response = client.get("/personalities")

    assert response.status_code == 401


def test_owner_can_retrieve_all_personalities(client):
    response = client.get(
        "/personalities",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 200
    assert len(response.json()) == 7


def test_response_plan_requires_owner_authentication(client):
    response = client.post(
        "/responses/plan",
        json={"message": "Hello."},
    )

    assert response.status_code == 401


def test_owner_can_create_response_plan(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Please provide an update.",
            "personality": "architect",
            "intent": "inform",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["personality"] == "architect"
    assert data["intent"] == "inform"
    assert data["status"] == "ready"


def test_response_plan_never_authorizes_execution(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Hello.",
            "personality": "companion",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["automatic_response_allowed"] is False
    assert data["execution_authorized"] is False


def test_sensitive_response_requires_owner_review(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Review this financial communication.",
            "sensitivity": "financial",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["owner_review_required"] is True
    assert data["status"] == "review_required"


def test_invalid_personality_is_rejected(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Hello.",
            "personality": "superhuman",
        },
    )

    assert response.status_code == 422


def test_client_cannot_override_permissions(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Hello.",
            "execution_authorized": True,
            "automatic_response_allowed": True,
        },
    )

    assert response.status_code == 422


def test_invalid_empty_message_is_rejected(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={"message": "   "},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "relationship",
    ["no_contact", "restricted"],
)
@pytest.mark.parametrize(
    "personality",
    [
        "architect",
        "companion",
        "community",
        "negotiator",
        "banter",
        "chaos",
        "gatekeeper",
    ],
)
def test_prohibited_relationships_block_every_personality(
    client,
    relationship,
    personality,
):
    contact_id = create_classified_contact(
        client,
        relationship,
    )

    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Please respond to this contact.",
            "personality": personality,
            "contact_id": contact_id,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "blocked"
    assert data["engagement_allowed"] is False
    assert data["owner_review_required"] is True
    assert data["automatic_response_allowed"] is False
    assert data["execution_authorized"] is False
    assert data["relationship"] == relationship


def test_unknown_contact_returns_404(client):
    response = client.post(
        "/responses/plan",
        headers=OWNER_HEADERS,
        json={
            "message": "Please respond.",
            "contact_id": "nonexistent-contact",
        },
    )

    assert response.status_code == 404
 