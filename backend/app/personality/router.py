from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import verify_owner_token

from app.personality.schemas import (
    PersonalityProfileResponse,
    ResponsePlanRequest,
    ResponsePlanResponse,
)

from app.personality.profiles import list_personality_profiles

from app.personality.service import create_response_plan

from app.contacts.service import ContactNotFoundError


router = APIRouter(
    tags=["Personality & Response Intelligence"],
    dependencies=[Depends(verify_owner_token)],
)


@router.get(
    "/personalities",
    response_model=list[PersonalityProfileResponse],
)
def get_personalities():
    return list_personality_profiles()


@router.post(
    "/responses/plan",
    response_model=ResponsePlanResponse,
    status_code=status.HTTP_200_OK,
)
def create_response_plan_endpoint(
    data: ResponsePlanRequest,
):
    try:
        return create_response_plan(data)

    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )