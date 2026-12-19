from sqlalchemy.exc import IntegrityError

from app.contacts import repository
from app.contacts.schemas import (
    ContactCreate,
    ContactDecisionResponse,
    ContactResponse,
)
from app.core.database import is_unique_constraint_violation
from app.intelligence.relationships import Contact, evaluate_relationship


class DuplicateContactError(Exception):
    """Raised when a phone number is already registered."""


class ContactNotFoundError(Exception):
    """Raised when a contact does not exist."""


def register_contact(data: ContactCreate) -> ContactResponse:
    try:
        row = repository.create_contact(
            display_name=data.display_name,
            phone_number=data.phone_number,
        )
    except IntegrityError as exc:
        if is_unique_constraint_violation(exc):
            raise DuplicateContactError from exc

        raise

    return ContactResponse(**row)


def retrieve_contact(contact_id: str) -> ContactResponse:
    row = repository.get_contact(contact_id)

    if row is None:
        raise ContactNotFoundError

    return ContactResponse(**row)


def retrieve_contact_by_phone_number(
    phone_number: str,
) -> ContactResponse | None:
    row = repository.get_contact_by_phone_number(phone_number)

    if row is None:
        return None

    return ContactResponse(**row)


def retrieve_contacts() -> list[ContactResponse]:
    return [
        ContactResponse(**row)
        for row in repository.list_contacts()
    ]


def classify_contact(
    contact_id: str,
    relationship: str,
) -> ContactResponse:
    row = repository.classify_contact(
        contact_id=contact_id,
        relationship=relationship,
    )

    if row is None:
        raise ContactNotFoundError

    return ContactResponse(**row)


def get_contact_decision(
    contact_id: str,
) -> ContactDecisionResponse:
    contact_response = retrieve_contact(contact_id)

    contact = Contact(
        contact_id=contact_response.contact_id,
        display_name=contact_response.display_name,
        phone_number=contact_response.phone_number,
        relationship=contact_response.relationship,
        owner_verified=contact_response.owner_verified,
    )

    decision = evaluate_relationship(contact)

    return ContactDecisionResponse(**decision.model_dump())
