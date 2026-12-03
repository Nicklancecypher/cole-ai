
from fastapi import APIRouter, Depends, HTTPException, status

from app.contacts import service
from app.contacts.schemas import (
    ContactClassification,
    ContactCreate,
    ContactDecisionResponse,
    ContactResponse,
)
from app.contacts.service import (
    ContactNotFoundError,
    DuplicateContactError,
)
from app.core.security import verify_owner_token


router = APIRouter(
    prefix="/contacts",
    tags=["Contacts"],
    dependencies=[Depends(verify_owner_token)],
)


@router.post(
    "",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_contact(data: ContactCreate):
    try:
        return service.register_contact(data)
    except DuplicateContactError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A contact with this phone number already exists.",
        )


@router.get("", response_model=list[ContactResponse])
def get_contacts():
    return service.retrieve_contacts()


@router.get("/{contact_id}", response_model=ContactResponse)
def get_contact(contact_id: str):
    try:
        return service.retrieve_contact(contact_id)
    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )


@router.patch(
    "/{contact_id}/classification",
    response_model=ContactResponse,
)
def update_contact_classification(
    contact_id: str,
    data: ContactClassification,
):
    try:
        return service.classify_contact(
            contact_id=contact_id,
            relationship=data.relationship.value,
        )
    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )


@router.get(
    "/{contact_id}/decision",
    response_model=ContactDecisionResponse,
)
def get_contact_relationship_decision(contact_id: str):
    try:
        return service.get_contact_decision(contact_id)
    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )
