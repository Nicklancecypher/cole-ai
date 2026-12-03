from app.contacts import service as contact_service

from app.contacts.service import ContactNotFoundError

from app.intelligence.relationships import (
    Contact,
    evaluate_relationship,
)

from app.priorities.engine import evaluate_priority

from app.priorities.schemas import (
    PriorityAssessmentRequest,
    PriorityAssessmentResponse,
)


def assess_priority(
    data: PriorityAssessmentRequest,
) -> PriorityAssessmentResponse:

    relationship_decision = None

    if data.contact_id is not None:

        contact_response = contact_service.retrieve_contact(
            data.contact_id
        )

        contact = Contact(
            contact_id=contact_response.contact_id,
            display_name=contact_response.display_name,
            phone_number=contact_response.phone_number,
            relationship=contact_response.relationship,
            owner_verified=contact_response.owner_verified,
        )

        relationship_decision = evaluate_relationship(contact)

    return evaluate_priority(
        data=data,
        relationship_decision=relationship_decision,
    )