from app.contacts import service as contacts_service
from app.whatsapp import repository
from app.intelligence.relationships import (
    Contact,
    RelationshipType,
    evaluate_relationship,
)
from app.whatsapp.schemas import (
    IncomingMessageDecision,
    NormalizedWhatsAppMessage,
    IncomingMessageProcessingResult,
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


def determine_processing_outcome(
    decision: IncomingMessageDecision,
) -> str:
    """Translate relationship permissions into an event outcome."""

    if not decision.engagement_allowed:
        return "engagement_blocked"

    if decision.owner_review_required:
        return "review_required"

    return "accepted"


def process_incoming_message(
    message: NormalizedWhatsAppMessage,
) -> IncomingMessageProcessingResult:
    """
    Evaluate and persist an incoming WhatsApp message.

    Existing message IDs are returned without repeating contact
    resolution or relationship-policy evaluation.
    """

    # First check whether this Meta message was already processed.
    existing_event = repository.get_message_event(message.message_id)

    if existing_event is not None:
        return IncomingMessageProcessingResult(
            message_id=existing_event["message_id"],
            event_created=False,
            duplicate=True,
            contact_id=existing_event["contact_id"],
            relationship=RelationshipType(existing_event["relationship"]),
            engagement_allowed=bool(existing_event["engagement_allowed"]),
            relationship_automatic_response_allowed=bool(
                existing_event[
                    "relationship_automatic_response_allowed"
                ]
            ),
            owner_review_required=bool(
                existing_event["owner_review_required"]
            ),
            processing_outcome=existing_event["processing_outcome"],
            outbound_execution_authorized=False,
        )

    # Resolve contact and evaluate existing deterministic policies.
    decision = evaluate_incoming_message_relationship(message)

    outcome = determine_processing_outcome(decision)

    inserted = repository.create_message_event(
        message_id=message.message_id,
        sender_id=message.sender_id,
        timestamp=message.timestamp,
        message_type=message.message_type,
        phone_number_id=message.phone_number_id,
        contact_id=decision.contact_id,
        contact_matched=decision.contact_matched,
        relationship=decision.relationship.value,
        engagement_allowed=decision.engagement_allowed,
        relationship_automatic_response_allowed=(
            decision.relationship_automatic_response_allowed
        ),
        owner_review_required=decision.owner_review_required,
        outbound_execution_authorized=False,
        processing_outcome=outcome,
    )

    if inserted:
        return IncomingMessageProcessingResult(
            message_id=message.message_id,
            event_created=True,
            duplicate=False,
            contact_id=decision.contact_id,
            relationship=decision.relationship,
            engagement_allowed=decision.engagement_allowed,
            relationship_automatic_response_allowed=(
                decision.relationship_automatic_response_allowed
            ),
            owner_review_required=decision.owner_review_required,
            processing_outcome=outcome,
            outbound_execution_authorized=False,
        )

    # Another concurrent request may have inserted this message first.
    # Return the authoritative persisted event rather than overwriting it.
    existing_event = repository.get_message_event(message.message_id)

    if existing_event is None:
        raise RuntimeError(
            "Message event insertion failed and no existing event was found."
        )

    return IncomingMessageProcessingResult(
        message_id=existing_event["message_id"],
        event_created=False,
        duplicate=True,
        contact_id=existing_event["contact_id"],
        relationship=RelationshipType(existing_event["relationship"]),
        engagement_allowed=bool(existing_event["engagement_allowed"]),
        relationship_automatic_response_allowed=bool(
            existing_event["relationship_automatic_response_allowed"]
        ),
        owner_review_required=bool(existing_event["owner_review_required"]),
        processing_outcome=existing_event["processing_outcome"],
        outbound_execution_authorized=False,
    )
