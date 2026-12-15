import sqlite3
import uuid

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
        tmp_path / "test_response_studio.db",
    )

    with TestClient(app) as test_client:
        yield test_client


def create_contact(client, name="Response Studio Contact"):
    response = client.post(
        "/contacts",
        headers=OWNER_HEADERS,
        json={
            "display_name": name,
            "phone_number": f"+2547{uuid.uuid4().int % 100000000:08d}",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["contact_id"]


def classify_contact(client, contact_id, relationship):
    response = client.patch(
        f"/contacts/{contact_id}/classification",
        headers=OWNER_HEADERS,
        json={"relationship": relationship},
    )

    assert response.status_code == 200, response.text

    return response.json()


def create_draft(client, contact_id, **overrides):
    payload = {
        "contact_id": contact_id,
        "personality": "architect",
        "intent": "inform",
        "sensitivity": "normal",
        "objective": "Share the project update.",
    }

    payload.update(overrides)

    return client.post(
        "/response-studio/drafts",
        headers=OWNER_HEADERS,
        json=payload,
    )


def database_connection():
    return sqlite3.connect(settings.database_path)


def test_response_studio_requires_owner_authentication(client):
    response = client.get("/response-studio/drafts")

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        (
            "POST",
            "/response-studio/drafts",
            {
                "contact_id": "contact_001",
                "objective": "Share an update.",
            },
        ),
        (
            "PATCH",
            "/response-studio/drafts/draft_001",
            {"draft_text": "Updated draft."},
        ),
        (
            "POST",
            "/response-studio/drafts/draft_001/archive",
            None,
        ),
    ],
)
def test_response_studio_write_endpoints_require_owner_authentication(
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


def test_owner_can_generate_draft_for_unverified_contact(client):
    contact_id = create_contact(client)

    response = create_draft(client, contact_id)

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["contact_id"] == contact_id
    assert data["status"] == "review_required"
    assert data["owner_verified"] is False
    assert data["owner_review_required"] is True
    assert data["automatic_response_allowed"] is False
    assert data["execution_authorized"] is False
    assert data["revision"] == 1


def test_verified_friend_can_receive_draft_without_mandatory_review(client):
    contact_id = create_contact(client)

    classify_contact(client, contact_id, "friend")

    response = create_draft(client, contact_id)

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["status"] == "draft"
    assert data["owner_verified"] is True
    assert data["owner_review_required"] is False


@pytest.mark.parametrize(
    "relationship",
    ["restricted", "no_contact"],
)
def test_prohibited_relationships_block_draft_generation(
    client,
    relationship,
):
    contact_id = create_contact(client)

    classify_contact(client, contact_id, relationship)

    response = create_draft(client, contact_id)

    assert response.status_code == 403

    listing = client.get(
        "/response-studio/drafts",
        headers=OWNER_HEADERS,
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 0

    with database_connection() as connection:
        events = connection.execute(
            """
            SELECT event_type, metadata_json
            FROM response_draft_events
            WHERE event_type = 'generation_blocked'
            """
        ).fetchall()

    assert len(events) == 1
    assert events[0][0] == "generation_blocked"
    assert relationship in events[0][1]


@pytest.mark.parametrize(
    "relationship",
    ["restricted", "no_contact"],
)
def test_unverified_prohibited_contact_is_also_blocked(
    client,
    relationship,
):
    contact_id = create_contact(client)

    classify_contact(client, contact_id, relationship)

    with database_connection() as connection:
        connection.execute(
            """
            UPDATE contacts
            SET owner_verified = 0
            WHERE contact_id = ?
            """,
            (contact_id,),
        )
        connection.commit()

    response = create_draft(client, contact_id)

    assert response.status_code == 403


@pytest.mark.parametrize(
    "sensitivity",
    ["personal", "legal", "financial", "safety", "security"],
)
def test_sensitive_drafts_require_owner_review(
    client,
    sensitivity,
):
    contact_id = create_contact(client)

    classify_contact(client, contact_id, "friend")

    response = create_draft(
        client,
        contact_id,
        sensitivity=sensitivity,
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["status"] == "review_required"
    assert data["owner_review_required"] is True
    assert data["automatic_response_allowed"] is False
    assert data["execution_authorized"] is False


def test_unknown_contact_returns_404(client):
    response = create_draft(
        client,
        "nonexistent-contact",
    )

    assert response.status_code == 404


def test_owner_can_list_and_retrieve_drafts(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)

    assert created.status_code == 201

    draft_id = created.json()["draft_id"]

    listing = client.get(
        "/response-studio/drafts",
        headers=OWNER_HEADERS,
    )

    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["drafts"][0]["draft_id"] == draft_id

    retrieved = client.get(
        f"/response-studio/drafts/{draft_id}",
        headers=OWNER_HEADERS,
    )

    assert retrieved.status_code == 200
    assert retrieved.json()["draft_id"] == draft_id


def test_draft_list_supports_status_and_contact_filters(client):
    first_contact = create_contact(client, "First Contact")
    second_contact = create_contact(client, "Second Contact")

    first = create_draft(client, first_contact)
    second = create_draft(client, second_contact)

    assert first.status_code == 201
    assert second.status_code == 201

    filtered = client.get(
        "/response-studio/drafts",
        headers=OWNER_HEADERS,
        params={
            "status": "review_required",
            "contact_id": first_contact,
        },
    )

    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["drafts"][0]["contact_id"] == first_contact


def test_owner_can_edit_draft_and_revision_hash_changes(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)

    draft_id = created.json()["draft_id"]
    original = created.json()

    updated = client.patch(
        f"/response-studio/drafts/{draft_id}",
        headers=OWNER_HEADERS,
        json={"draft_text": "The revised project update."},
    )

    assert updated.status_code == 200, updated.text

    data = updated.json()

    assert data["draft_text"] == "The revised project update."
    assert data["revision"] == original["revision"] + 1
    assert data["content_hash"] != original["content_hash"]


def test_archived_draft_cannot_be_edited(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)
    draft_id = created.json()["draft_id"]

    archived = client.post(
        f"/response-studio/drafts/{draft_id}/archive",
        headers=OWNER_HEADERS,
    )

    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert archived.json()["archived_at"] is not None

    edited = client.patch(
        f"/response-studio/drafts/{draft_id}",
        headers=OWNER_HEADERS,
        json={"draft_text": "Attempted edit after archive."},
    )

    assert edited.status_code == 409


def test_archiving_is_idempotent(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)
    draft_id = created.json()["draft_id"]

    first = client.post(
        f"/response-studio/drafts/{draft_id}/archive",
        headers=OWNER_HEADERS,
    )

    second = client.post(
        f"/response-studio/drafts/{draft_id}/archive",
        headers=OWNER_HEADERS,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["status"] == "archived"

    audit = client.get(
        f"/response-studio/drafts/{draft_id}/audit",
        headers=OWNER_HEADERS,
    )

    archive_events = [
        event
        for event in audit.json()["events"]
        if event["event_type"] == "archived"
    ]

    assert len(archive_events) == 1


def test_draft_audit_records_generation_and_edit(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)
    draft_id = created.json()["draft_id"]

    edited = client.patch(
        f"/response-studio/drafts/{draft_id}",
        headers=OWNER_HEADERS,
        json={"draft_text": "Edited and verified wording."},
    )

    assert edited.status_code == 200

    audit = client.get(
        f"/response-studio/drafts/{draft_id}/audit",
        headers=OWNER_HEADERS,
    )

    assert audit.status_code == 200

    events = audit.json()["events"]
    event_types = {event["event_type"] for event in events}

    assert audit.json()["total"] == 2
    assert event_types == {"generated", "edited"}

    for event in events:
        assert event["content_hash"]
        assert event["character_count"] is not None
        assert event["execution_authorized"] is False


def test_unknown_draft_returns_404(client):
    response = client.get(
        "/response-studio/drafts/nonexistent-draft",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 404


def test_unknown_draft_audit_returns_404(client):
    response = client.get(
        "/response-studio/drafts/nonexistent-draft/audit",
        headers=OWNER_HEADERS,
    )

    assert response.status_code == 404


def test_owner_instruction_is_not_inserted_into_draft_body(client):
    contact_id = create_contact(client)

    response = create_draft(
        client,
        contact_id,
        owner_instruction="INTERNAL_ONLY_DIRECTION_83921",
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["owner_instruction"] == "INTERNAL_ONLY_DIRECTION_83921"
    assert "INTERNAL_ONLY_DIRECTION_83921" not in data["draft_text"]


def test_client_cannot_submit_raw_message_or_execution_fields(client):
    contact_id = create_contact(client)

    response = create_draft(
        client,
        contact_id,
        message="RAW_INBOUND_MESSAGE_73921",
        execution_authorized=True,
        automatic_response_allowed=True,
    )

    assert response.status_code == 422


def test_client_cannot_override_draft_permissions(client):
    contact_id = create_contact(client)

    response = create_draft(
        client,
        contact_id,
        execution_authorized=True,
    )

    assert response.status_code == 422


def test_draft_update_rejects_execution_fields(client):
    contact_id = create_contact(client)

    created = create_draft(client, contact_id)
    draft_id = created.json()["draft_id"]

    response = client.patch(
        f"/response-studio/drafts/{draft_id}",
        headers=OWNER_HEADERS,
        json={
            "draft_text": "Updated text.",
            "execution_authorized": True,
        },
    )

    assert response.status_code == 422


def test_draft_never_authorizes_execution(client):
    contact_id = create_contact(client)

    response = create_draft(client, contact_id)

    assert response.status_code == 201

    data = response.json()

    assert data["automatic_response_allowed"] is False
    assert data["execution_authorized"] is False


def test_draft_creation_persists_content_hash_and_event(client):
    contact_id = create_contact(client)

    response = create_draft(client, contact_id)

    assert response.status_code == 201

    data = response.json()

    with database_connection() as connection:
        row = connection.execute(
            """
            SELECT draft_text, content_hash, revision
            FROM response_drafts
            WHERE draft_id = ?
            """,
            (data["draft_id"],),
        ).fetchone()

        event = connection.execute(
            """
            SELECT event_type, content_hash, revision
            FROM response_draft_events
            WHERE draft_id = ?
            """,
            (data["draft_id"],),
        ).fetchone()

    assert row is not None
    assert row[1] == data["content_hash"]
    assert row[2] == 1

    assert event is not None
    assert event[0] == "generated"
    assert event[1] == data["content_hash"]
    assert event[2] == 1


def test_raw_message_payload_is_not_persisted(client):
    contact_id = create_contact(client)

    raw_message = "RAW_WHATSAPP_CONTENT_92741"

    response = create_draft(
        client,
        contact_id,
        message=raw_message,
    )

    assert response.status_code == 422

    with database_connection() as connection:
        tables = [
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        ]

        for table in tables:
            columns = [
                row[1]
                for row in connection.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            ]

            for column in columns:
                value = connection.execute(
                    f'SELECT "{column}" FROM "{table}" '
                    f'WHERE CAST("{column}" AS TEXT) LIKE ? LIMIT 1',
                    (f"%{raw_message}%",),
                ).fetchone()

                assert value is None, (
                    f"Raw message found in {table}.{column}"
                )


def test_blocked_attempt_does_not_create_a_response_draft(client):
    contact_id = create_contact(client)

    classify_contact(client, contact_id, "no_contact")

    response = create_draft(client, contact_id)

    assert response.status_code == 403

    with database_connection() as connection:
        draft_count = connection.execute(
            "SELECT COUNT(*) FROM response_drafts"
        ).fetchone()[0]

        blocked_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM response_draft_events
            WHERE event_type = 'generation_blocked'
            """
        ).fetchone()[0]

    assert draft_count == 0
    assert blocked_count == 1