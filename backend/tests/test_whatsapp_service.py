from app.contacts import service as contacts_service
from app.contacts.schemas import ContactCreate
from app.core.config import settings
from app.intelligence.relationships import RelationshipType
from app.whatsapp.schemas import NormalizedWhatsAppMessage
from app.whatsapp.service import evaluate_incoming_message_relationship


def create_message(sender_id: str) -> NormalizedWhatsAppMessage:
    return NormalizedWhatsAppMessage(
        message_id="wamid.test123",
        sender_id=sender_id,
        timestamp="1796450000",
        message_type="text",
        text="Hello COLE AI",
    )


def test_unknown_sender_gets_conservative_new_contact_policy(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_whatsapp.db",
    )

    decision = evaluate_incoming_message_relationship(
        create_message("254712345678")
    )

    assert decision.contact_matched is False
    assert decision.contact_id is None
    assert decision.relationship == RelationshipType.NEW_CONTACT
    assert decision.engagement_allowed is True
    assert decision.relationship_automatic_response_allowed is False
    assert decision.owner_review_required is True
    assert decision.outbound_execution_authorized is False


def test_registered_no_contact_sender_is_blocked(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_whatsapp.db",
    )

    registered = contacts_service.register_contact(
        ContactCreate(
            display_name="Restricted Person",
            phone_number="+254712345678",
        )
    )

    contacts_service.classify_contact(
        registered.contact_id,
        RelationshipType.NO_CONTACT.value,
    )

    decision = evaluate_incoming_message_relationship(
        create_message("254712345678")
    )

    assert decision.contact_matched is True
    assert decision.contact_id == registered.contact_id
    assert decision.relationship == RelationshipType.NO_CONTACT
    assert decision.engagement_allowed is False
    assert decision.relationship_automatic_response_allowed is False
    assert decision.owner_review_required is True
    assert decision.outbound_execution_authorized is False


def test_registered_friend_policy_does_not_authorize_outbound_execution(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "database_path",
        tmp_path / "test_whatsapp.db",
    )

    registered = contacts_service.register_contact(
        ContactCreate(
            display_name="Trusted Friend",
            phone_number="+254712345679",
        )
    )

    contacts_service.classify_contact(
        registered.contact_id,
        RelationshipType.FRIEND.value,
    )

    decision = evaluate_incoming_message_relationship(
        create_message("254712345679")
    )

    assert decision.contact_matched is True
    assert decision.relationship == RelationshipType.FRIEND
    assert decision.engagement_allowed is True
    assert decision.relationship_automatic_response_allowed is True

    # The relationship policy is not permission to send a message.
    assert decision.outbound_execution_authorized is False