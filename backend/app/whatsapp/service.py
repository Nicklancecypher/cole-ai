from app.contacts import service as contacts_service
from app.intelligence.relationships import (
    Contact,
    RelationshipType,
    evaluate_relationship,
)
from app.whatsapp.schemas import (
    IncomingMessageDecision,
    NormalizedWhatsAppMessage,
)


def evaluate_incoming_message_relationship(
    message: NormalizedWhatsAppMessage,
) -> IncomingMessageDecision:
    """Resolve an incoming sender and evaluate relationship permissions."""

    registered_contact = contacts_service.retrieve_contact_by_phone_number(
        message.sender_id
    )

    if registered_contact is not None:
        contact = Contact(
            contact_id=registered_contact.contact_id,
            display_name=registered_contact.display_name,
            phone_number=registered_contact.phone_number,
            relationship=registered_contact.relationship,
            owner_verified=registered_contact.owner_verified,
        )
    else:
        # Unknown senders are never automatically registered or trusted.
        contact = Contact(
            contact_id="unregistered",
            display_name="Unregistered sender",
            phone_number=message.sender_id,
            relationship=RelationshipType.NEW_CONTACT,
            owner_verified=False,
        )

    decision = evaluate_relationship(contact)

    return IncomingMessageDecision(
        message_id=message.message_id,
        contact_id=registered_contact.contact_id if registered_contact else None,
        contact_matched=registered_contact is not None,
        relationship=decision.relationship,
        engagement_allowed=decision.engagement_allowed,
        relationship_automatic_response_allowed=(
            decision.automatic_response_allowed
        ),
        owner_review_required=decision.owner_review_required,
        reason=decision.reason,
        outbound_execution_authorized=False,
    )