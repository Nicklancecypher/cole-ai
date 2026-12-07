
from app.core.config import settings
import pytest
from concurrent.futures import ThreadPoolExecutor
from app.whatsapp.repository import (
    create_message_event,
    get_message_event,
)


def sample_event(**overrides):
    event = {
        "message_id": "wamid.test123",
        "sender_id": "254712345678",
        "timestamp": "1796450000",
        "message_type": "text",
        "phone_number_id": "123456789",
        "contact_id": None,
        "contact_matched": False,
        "relationship": "new_contact",
        "engagement_allowed": True,
        "relationship_automatic_response_allowed": False,
        "owner_review_required": True,
        "outbound_execution_authorized": False,
        "processing_outcome": "review_required",
    }
    event.update(overrides)
    return event


def configure_test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_whatsapp.db",
    )


def test_create_message_event_persists_metadata(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    inserted = create_message_event(**sample_event())

    assert inserted is True

    event = get_message_event("wamid.test123")

    assert event is not None
    assert event["sender_id"] == "254712345678"
    assert event["relationship"] == "new_contact"
    assert event["processing_outcome"] == "review_required"
    assert event["owner_review_required"] == 1
    assert event["outbound_execution_authorized"] == 0

    # Message content is deliberately absent from persistence.
    assert "text" not in event


def test_duplicate_message_id_is_not_inserted_twice(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    first_insert = create_message_event(**sample_event())

    second_insert = create_message_event(
        **sample_event(sender_id="254799999999")
    )

    assert first_insert is True
    assert second_insert is False

    event = get_message_event("wamid.test123")

    assert event is not None
    assert event["sender_id"] == "254712345678"


def test_blocked_message_event_can_be_persisted(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    inserted = create_message_event(
        **sample_event(
            contact_id="contact-123",
            contact_matched=True,
            relationship="no_contact",
            engagement_allowed=False,
            relationship_automatic_response_allowed=False,
            owner_review_required=True,
            processing_outcome="engagement_blocked",
        )
    )

    assert inserted is True

    event = get_message_event("wamid.test123")

    assert event is not None
    assert event["relationship"] == "no_contact"
    assert event["engagement_allowed"] == 0
    assert event["processing_outcome"] == "engagement_blocked"

def test_concurrent_duplicate_deliveries_create_only_one_event(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    # Initialize the table before starting concurrent inserts.
    get_message_event("setup")

    def insert_event():
        return create_message_event(**sample_event())

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(
            lambda _: insert_event(),
            range(8),
        ))

    # Exactly one request must successfully insert the event.
    assert results.count(True) == 1
    assert results.count(False) == 7

    event = get_message_event("wamid.test123")

    assert event is not None
    assert event["message_id"] == "wamid.test123"


def test_non_duplicate_integrity_errors_are_not_ignored(
    tmp_path,
    monkeypatch,
):
    import sqlite3

    configure_test_database(tmp_path, monkeypatch)

    with pytest.raises(sqlite3.IntegrityError):
        create_message_event(
            **sample_event(processing_outcome="invalid_outcome")
        )

    # A failed insert must not prevent a later valid insert.
    inserted = create_message_event(**sample_event())

    assert inserted is True
