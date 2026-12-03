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
        tmp_path / "test_priority.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def test_priority_endpoint_requires_owner_authentication(client):
    response = client.post(
        "/priorities/assessments",
        json={
            "item_id": "unauthorized-item",
            "summary": "Unauthorized assessment",
            "urgency": 3,
            "importance": 3,
            "consequence": 3,
        },
    )

    assert response.status_code == 401


def test_owner_can_assess_priority(client):
    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "project-deadline",
            "summary": "Important project deadline",
            "urgency": 4,
            "importance": 4,
            "consequence": 3,
            "source_reliability": 4,
            "evidence": [
                "Deadline confirmed by project owner",
                "Delivery requirement documented",
            ],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["item_id"] == "project-deadline"
    assert data["priority"] == "p1"
    assert data["escalation_recommended"] is True
    assert data["owner_review_required"] is True
    assert data["engagement_allowed"] is None
    assert data["automatic_response_allowed"] is None
    assert data["policy_version"] == "1.0.0"


def test_priority_assessment_uses_contact_relationship(client):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "Priority Test Contact",
            "phone_number": "+254712345691",
        },
    )

    assert created.status_code == 201

    contact_id = created.json()["contact_id"]

    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "contact-message",
            "summary": "Message from a new contact",
            "urgency": 2,
            "importance": 2,
            "consequence": 2,
            "contact_id": contact_id,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["relationship"] == "new_contact"
    assert data["engagement_allowed"] is True
    assert data["automatic_response_allowed"] is False
    assert data["owner_review_required"] is True


def test_no_contact_policy_overrides_engagement_permission(client):
    created = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": "No Contact Test",
            "phone_number": "+254712345692",
        },
    )

    assert created.status_code == 201

    contact_id = created.json()["contact_id"]

    classified = client.patch(
        f"/contacts/{contact_id}/classification",
        headers=OWNER_HEADERS,
        json={"relationship": "no_contact"},
    )

    assert classified.status_code == 200

    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "restricted-message",
            "summary": "Critical item associated with restricted contact",
            "urgency": 5,
            "importance": 5,
            "consequence": 5,
            "contact_id": contact_id,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["priority"] == "p0"
    assert data["escalation_recommended"] is True
    assert data["engagement_allowed"] is False
    assert data["automatic_response_allowed"] is False
    assert data["owner_review_required"] is True


def test_unknown_contact_returns_404(client):
    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "unknown-contact-item",
            "summary": "Assessment with unknown contact",
            "urgency": 2,
            "importance": 2,
            "consequence": 2,
            "contact_id": "does-not-exist",
        },
    )

    assert response.status_code == 404


def test_invalid_priority_input_returns_422(client):
    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "invalid-item",
            "summary": "Invalid urgency",
            "urgency": 10,
            "importance": 2,
            "consequence": 2,
        },
    )

    assert response.status_code == 422


def test_priority_api_rejects_client_permission_overrides(client):
    response = client.post(
        "/priorities/assessments",
        headers=OWNER_HEADERS,
        json={
            "item_id": "permission-override",
            "summary": "Attempt to override authorization",
            "urgency": 3,
            "importance": 3,
            "consequence": 3,
            "engagement_allowed": True,
            "automatic_response_allowed": True,
        },
    )

    assert response.status_code == 422