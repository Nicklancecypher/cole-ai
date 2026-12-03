from app.contacts.service import (
    ContactNotFoundError,
    get_contact_decision,
)

from app.personality.engine import evaluate_response_plan
from app.personality.schemas import ResponsePlanRequest


def create_response_plan(
    request: ResponsePlanRequest,
):
    relationship_decision = None

    if request.contact_id is not None:
        relationship_decision = get_contact_decision(
            request.contact_id
        )

    return evaluate_response_plan(
        request=request,
        relationship_decision=relationship_decision,
    )