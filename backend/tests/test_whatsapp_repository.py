from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.whatsapp import repository


def create_event(**overrides):
    event = {
        "message_id": f"wamid.repository-test-{uuid4().hex}",
        "sender_id": "254712345678",
        "timestamp": "1796450000",
        "message_type": "text",
        "phone_number_id": "phone-number-001",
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


def test_create_message_event_persists_incoming_metadata():
    event = create_event()

    created = repository.create_message_event(**event)

    assert created is True

    stored = repository.get_message_event(event["message_id"])

    assert stored is not None
    assert stored["message_id"] == event["message_id"]
    assert stored["sender_id"] == event["sender_id"]
    assert stored["relationship"] == "new_contact"
    assert stored["processing_outcome"] == "review_required"
    assert stored["outbound_execution_authorized"] is False


def test_duplicate_message_id_is_not_inserted_twice():
    event = create_event()

    first = repository.create_message_event(**event)
    second = repository.create_message_event(**event)

    assert first is True
    assert second is False


def test_blocked_message_event_can_be_persisted():
    event = create_event(
        contact_id="contact-123",
        contact_matched=True,
        relationship="no_contact",
        engagement_allowed=False,
        relationship_automatic_response_allowed=False,
        owner_review_required=True,
        processing_outcome="engagement_blocked",
    )

    inserted = repository.create_message_event(**event)

    assert inserted is True

    stored = repository.get_message_event(event["message_id"])

    assert stored is not None
    assert stored["relationship"] == "no_contact"
    assert stored["engagement_allowed"] is False
    assert stored["processing_outcome"] == "engagement_blocked"


def test_concurrent_duplicate_deliveries_create_only_one_event():
    event = create_event()

    # Initialize the table before concurrent inserts begin.
    repository.get_message_event(event["message_id"])

    def insert_event():
        return repository.create_message_event(**event)

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(
            lambda _: insert_event(),
            range(8),
        ))

    assert results.count(True) == 1
    assert results.count(False) == 7

    stored = repository.get_message_event(event["message_id"])

    assert stored is not None
    assert stored["message_id"] == event["message_id"]


def test_non_duplicate_integrity_errors_are_not_ignored():
    invalid_event = create_event(
        processing_outcome="invalid_outcome",
    )

    with pytest.raises(IntegrityError):
        repository.create_message_event(**invalid_event)

    # A failed insert must not prevent a later valid insert.
    valid_event = create_event()

    assert repository.create_message_event(**valid_event) is True


def test_outbound_execution_authorization_is_rejected():
    event = create_event(
        outbound_execution_authorized=True,
    )

    with pytest.raises(ValueError):
        repository.create_message_event(**event)

    assert repository.get_message_event(event["message_id"]) is None


def test_message_event_boolean_fields_are_normalized():
    event = create_event(
        contact_matched=True,
        engagement_allowed=False,
        relationship_automatic_response_allowed=False,
        owner_review_required=True,
    )

    repository.create_message_event(**event)

    stored = repository.get_message_event(event["message_id"])

    assert stored["contact_matched"] is True
    assert stored["engagement_allowed"] is False
    assert stored["relationship_automatic_response_allowed"] is False
    assert stored["owner_review_required"] is True
    assert isinstance(stored["outbound_execution_authorized"], bool)


def test_invalid_processing_outcome_is_rejected():
    event = create_event(
        processing_outcome="unauthorized_execution",
    )

    with pytest.raises(IntegrityError):
        repository.create_message_event(**event)

    assert repository.get_message_event(event["message_id"]) is None


def test_unknown_message_event_returns_none():
    assert (
        repository.get_message_event(
            f"wamid.unknown-{uuid4().hex}"
        )
        is None
    )
