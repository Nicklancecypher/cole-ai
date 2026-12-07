
from app.contacts import service as contacts_service
from app.contacts.schemas import ContactCreate
from app.core.config import settings
from app.intelligence.relationships import RelationshipType
from app.whatsapp import service as whatsapp_service
from app.whatsapp.repository import get_message_event
from app.whatsapp.schemas import NormalizedWhatsAppMessage


def configure_test_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_whatsapp.db",
    )


def create_message(
    message_id="wamid.processing123",
    sender_id="254712345678",
):
    return NormalizedWhatsAppMessage(
        message_id=message_id,
        sender_id=sender_id,
        timestamp="1796450000",
        message_type="text",
        text="Private message content",
        phone_number_id="123456789",
    )


def test_unknown_sender_is_persisted_for_owner_review(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    result = whatsapp_service.process_incoming_message(
        create_message()
    )

    assert result.event_created is True
    assert result.duplicate is False
    assert result.relationship == RelationshipType.NEW_CONTACT
    assert result.processing_outcome == "review_required"
    assert result.owner_review_required is True
    assert result.outbound_execution_authorized is False

    event = get_message_event("wamid.processing123")

    assert event is not None
    assert event["processing_outcome"] == "review_required"
    assert "Private message content" not in str(event)


def test_no_contact_message_is_persisted_as_blocked(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    contact = contacts_service.register_contact(
        ContactCreate(
            display_name="Do Not Engage",
            phone_number="+254712345678",
        )
    )

    contacts_service.classify_contact(
        contact.contact_id,
        RelationshipType.NO_CONTACT.value,
    )

    result = whatsapp_service.process_incoming_message(
        create_message()
    )

    assert result.event_created is True
    assert result.relationship == RelationshipType.NO_CONTACT
    assert result.engagement_allowed is False
    assert result.processing_outcome == "engagement_blocked"
    assert result.outbound_execution_authorized is False


def test_duplicate_message_does_not_repeat_policy_evaluation(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    message = create_message()

    first_result = whatsapp_service.process_incoming_message(message)

    assert first_result.event_created is True

    def unexpected_evaluation(_message):
        raise AssertionError(
            "Duplicate message should not trigger policy evaluation."
        )

    monkeypatch.setattr(
        whatsapp_service,
        "evaluate_incoming_message_relationship",
        unexpected_evaluation,
    )

    duplicate_result = whatsapp_service.process_incoming_message(message)

    assert duplicate_result.event_created is False
    assert duplicate_result.duplicate is True
    assert duplicate_result.message_id == first_result.message_id
    assert (
        duplicate_result.processing_outcome
        == first_result.processing_outcome
    )

def test_duplicate_delivery_cannot_overwrite_original_event(
    tmp_path,
    monkeypatch,
):
    configure_test_database(tmp_path, monkeypatch)

    original_message = create_message(
        message_id="wamid.immutable123",
        sender_id="254712345678",
    )

    original_result = whatsapp_service.process_incoming_message(
        original_message
    )

    duplicate_message = create_message(
        message_id="wamid.immutable123",
        sender_id="254799999999",
    )

    duplicate_result = whatsapp_service.process_incoming_message(
        duplicate_message
    )

    assert original_result.event_created is True
    assert duplicate_result.duplicate is True
    assert duplicate_result.event_created is False

    event = get_message_event("wamid.immutable123")

    assert event is not None
    assert event["sender_id"] == "254712345678"