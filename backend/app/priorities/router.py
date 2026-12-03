from fastapi import APIRouter, Depends, HTTPException, status

from app.contacts.service import ContactNotFoundError
from app.core.security import verify_owner_token

from app.priorities.schemas import (
    PriorityAssessmentRequest,
    PriorityAssessmentResponse,
)

from app.priorities.service import assess_priority


router = APIRouter(
    prefix="/priorities",
    tags=["Priority Intelligence"],
    dependencies=[Depends(verify_owner_token)],
)


@router.post(
    "/assessments",
    response_model=PriorityAssessmentResponse,
    status_code=status.HTTP_200_OK,
)
def create_priority_assessment(
    data: PriorityAssessmentRequest,
):

    try:
        return assess_priority(data)

    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )