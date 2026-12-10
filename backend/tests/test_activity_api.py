import json

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.whatsapp import repository as whatsapp_repository


@pytest.fixture
def client(tmp_path, monkeypatch):
    database_path = tmp_path / "activity_test.db"
    monkeypatch.setattr(settings, "database_path", database_path)

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def owner_headers():
    return {"X-COLE-OWNER-TOKEN": settings.owner_api_token.get_secret_value()}

def seed_whatsapp_event(
    *,
    message_id="private-message-id-001",
    sender_id="private-sender-id-001",
    outcome="review_required",
):
    connection = whatsapp_repository.get_connection()

    try:
        connection.execute(
            """
            INSERT INTO whatsapp_message_events (
                message_id,
                sender_id,
                timestamp,
                message_type,
                phone_number_id,
                contact_id,
                contact_matched,
                relationship,
                engagement_allowed,
                relationship_automatic_response_allowed,
                owner_review_required,
                outbound_execution_authorized,
                processing_outcome,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                sender_id,
                "2026-12-10T05:00:00+00:00",
                "text",
                "private-phone-number-id",
                None,
                0,
                "unknown",
                0,
                0,
                1,
                0,
                outcome,
                "2026-12-10T05:01:00+00:00",
            ),
        )
        connection.commit()
    finally:
        connection.close()


def test_activity_requires_owner_authentication(client):
    response = client.get("/activity")

    assert response.status_code == 401


def test_activity_returns_empty_feed_when_no_events_exist(client, owner_headers):
    response = client.get("/activity", headers=owner_headers)

    assert response.status_code == 200
    assert response.json() == {
        "events": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
    }


def test_activity_returns_whatsapp_event_without_private_identifiers(
    client,
    owner_headers,
):
    seed_whatsapp_event()

    response = client.get("/activity", headers=owner_headers)

    assert response.status_code == 200

    body = response.json()
    assert body["total"] == 1
    assert len(body["events"]) == 1

    event = body["events"][0]

    assert event["source"] == "whatsapp"
    assert event["event_type"] == "message_review_required"
    assert event["status"] == "review_required"
    assert event["actor"] == "WhatsApp webhook"
    assert event["summary"] == (
        "Incoming WhatsApp message flagged for owner review"
    )
    assert event["occurred_at"] == "2026-12-10T05:00:00+00:00"
    assert event["recorded_at"] == "2026-12-10T05:01:00+00:00"
    assert event["reference_id"] is None
    assert event["execution_authorized"] is False
    assert event["event_id"].startswith("wa_")
    assert "private-message-id-001" not in event["event_id"]

    serialized = json.dumps(body)

    assert "private-message-id-001" not in serialized
    assert "private-sender-id-001" not in serialized
    assert "private-phone-number-id" not in serialized
    assert "sender_id" not in serialized
    assert "phone_number_id" not in serialized
    assert "message_id" not in serialized
    assert "contact_id" not in serialized


def test_activity_can_filter_by_source(client, owner_headers):
    seed_whatsapp_event()

    response = client.get(
        "/activity",
        params={"source": "approvals"},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["events"] == []
    assert response.json()["total"] == 0


def test_activity_can_filter_by_event_type(client, owner_headers):
    seed_whatsapp_event(outcome="review_required")

    response = client.get(
        "/activity",
        params={"event_type": "message_review_required"},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["events"][0]["event_type"] == (
        "message_review_required"
    )

    unmatched = client.get(
        "/activity",
        params={"event_type": "message_accepted"},
        headers=owner_headers,
    )

    assert unmatched.status_code == 200
    assert unmatched.json()["total"] == 0


def test_activity_pagination_metadata_is_returned(client, owner_headers):
    seed_whatsapp_event(
        message_id="private-message-id-001",
        sender_id="private-sender-id-001",
    )
    seed_whatsapp_event(
        message_id="private-message-id-002",
        sender_id="private-sender-id-002",
    )

    response = client.get(
        "/activity",
        params={"source": "whatsapp", "limit": 1, "offset": 1},
        headers=owner_headers,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["limit"] == 1
    assert response.json()["offset"] == 1
    assert len(response.json()["events"]) == 1


def test_activity_does_not_expose_mutation_routes(client, owner_headers):
    response = client.post("/activity", headers=owner_headers)

    assert response.status_code == 405


def test_activity_rejects_invalid_pagination(client, owner_headers):
    response = client.get(
        "/activity",
        params={"limit": 500},
        headers=owner_headers,
    )

    assert response.status_code == 422
