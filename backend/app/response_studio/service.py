from app.contacts.service import (
    ContactNotFoundError,
    retrieve_contact,
)
from app.intelligence.relationships import (
    Contact,
    RelationshipType,
    evaluate_relationship,
)
from app.personality.profiles import POLICY_VERSION
from app.personality.schemas import ResponseSensitivity

from app.response_studio import repository
from app.response_studio.drafting import (
    generate_draft_text,
    get_drafting_metadata,
)
from app.response_studio.schemas import (
    DraftCreate,
    DraftUpdate,
)


class DraftNotFoundError(Exception):
    """Raised when a response draft does not exist."""


class DraftGenerationBlockedError(Exception):
    """Raised when relationship policy prohibits draft generation."""


class ArchivedDraftError(Exception):
    """Raised when an archived draft is modified."""


SENSITIVE_LEVELS = {
    ResponseSensitivity.PERSONAL,
    ResponseSensitivity.LEGAL,
    ResponseSensitivity.FINANCIAL,
    ResponseSensitivity.SAFETY,
    ResponseSensitivity.SECURITY,
}


def generate_response_draft(data: DraftCreate) -> dict:
    contact = retrieve_contact(data.contact_id)

    # Hard block stored restricted classifications before evaluating
    # the conservative policy for unverified contacts.
    if contact.relationship in {
        RelationshipType.RESTRICTED,
        RelationshipType.NO_CONTACT,
    }:
        repository.record_blocked_attempt(
            contact_id=contact.contact_id,
            relationship=contact.relationship.value,
            reason="Relationship policy prohibits response generation.",
        )
        raise DraftGenerationBlockedError(
            "Response generation is prohibited for this contact."
        )

    relationship_contact = Contact(
        contact_id=contact.contact_id,
        display_name=contact.display_name,
        phone_number=contact.phone_number,
        relationship=contact.relationship,
        owner_verified=contact.owner_verified,
    )

    decision = evaluate_relationship(relationship_contact)

    if not decision.engagement_allowed:
        repository.record_blocked_attempt(
            contact_id=contact.contact_id,
            relationship=decision.relationship.value,
            reason=decision.reason,
        )
        raise DraftGenerationBlockedError(
            "Relationship policy prohibits response generation."
        )

    metadata = get_drafting_metadata(
        personality=data.personality,
        intent=data.intent,
    )

    draft_text = generate_draft_text(
        contact_name=contact.display_name,
        personality=data.personality,
        intent=data.intent,
        sensitivity=data.sensitivity,
        objective=data.objective,
        owner_instruction=data.owner_instruction,
    )

    owner_review_required = (
        decision.owner_review_required
        or not contact.owner_verified
        or data.sensitivity in SENSITIVE_LEVELS
    )

    status = (
        "review_required"
        if owner_review_required
        else "draft"
    )

    context_snapshot = {
        "contact_relationship": contact.relationship.value,
        "effective_relationship": decision.relationship.value,
        "owner_verified": contact.owner_verified,
        "engagement_allowed": decision.engagement_allowed,
        "owner_review_required": owner_review_required,
        "communication_style": metadata["communication_style"],
        "strategy": metadata["strategy"],
    }

    return repository.create_draft(
        contact_id=contact.contact_id,
        contact_name=contact.display_name,
        personality=data.personality.value,
        intent=data.intent.value,
        sensitivity=data.sensitivity.value,
        objective=data.objective,
        owner_instruction=data.owner_instruction,
        draft_text=draft_text,
        status=status,
        relationship=decision.relationship.value,
        owner_verified=contact.owner_verified,
        owner_review_required=owner_review_required,
        policy_version=POLICY_VERSION,
        context_snapshot=context_snapshot,
    )


def retrieve_draft(draft_id: str) -> dict:
    draft = repository.get_draft(draft_id)

    if draft is None:
        raise DraftNotFoundError

    return draft


def retrieve_drafts(
    *,
    status: str | None = None,
    contact_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    return repository.list_drafts(
        status=status,
        contact_id=contact_id,
        limit=limit,
        offset=offset,
    )


def edit_draft(
    draft_id: str,
    data: DraftUpdate,
) -> dict:
    try:
        draft = repository.update_draft(
            draft_id,
            draft_text=data.draft_text,
        )
    except ValueError as exc:
        raise ArchivedDraftError(str(exc)) from exc

    if draft is None:
        raise DraftNotFoundError

    return draft


def archive_response_draft(draft_id: str) -> dict:
    draft = repository.archive_draft(draft_id)

    if draft is None:
        raise DraftNotFoundError

    return draft


def retrieve_draft_audit(draft_id: str) -> dict:
    retrieve_draft(draft_id)

    events = repository.list_draft_events(draft_id)

    return {
        "draft_id": draft_id,
        "events": events,
        "total": len(events),
    }
