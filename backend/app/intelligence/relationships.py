from enum import Enum

from pydantic import BaseModel


class RelationshipType(str, Enum):
    INNER_CIRCLE = "inner_circle"
    FAMILY = "family"
    PROFESSIONAL = "professional"
    COLLABORATOR = "collaborator"
    FRIEND = "friend"
    ACQUAINTANCE = "acquaintance"
    NEIGHBOUR = "neighbour"
    NEW_CONTACT = "new_contact"
    VIP = "vip"
    RESTRICTED = "restricted"
    NO_CONTACT = "no_contact"


class Contact(BaseModel):
    contact_id: str
    display_name: str
    phone_number: str
    relationship: RelationshipType = RelationshipType.NEW_CONTACT
    owner_verified: bool = False


class RelationshipDecision(BaseModel):
    contact_id: str
    relationship: RelationshipType
    engagement_allowed: bool
    automatic_response_allowed: bool
    owner_review_required: bool
    reason: str


# These are default policies, not permanent permissions.
DEFAULT_POLICIES = {
    RelationshipType.INNER_CIRCLE: {
        "engagement_allowed": True,
        "automatic_response_allowed": True,
        "owner_review_required": False,
    },
    RelationshipType.FAMILY: {
        "engagement_allowed": True,
        "automatic_response_allowed": True,
        "owner_review_required": False,
    },
    RelationshipType.PROFESSIONAL: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.COLLABORATOR: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.FRIEND: {
        "engagement_allowed": True,
        "automatic_response_allowed": True,
        "owner_review_required": False,
    },
    RelationshipType.ACQUAINTANCE: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.NEIGHBOUR: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.NEW_CONTACT: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.VIP: {
        "engagement_allowed": True,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.RESTRICTED: {
        "engagement_allowed": False,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
    RelationshipType.NO_CONTACT: {
        "engagement_allowed": False,
        "automatic_response_allowed": False,
        "owner_review_required": True,
    },
}


def evaluate_relationship(contact: Contact) -> RelationshipDecision:
    """
    Evaluate a contact against COLE AI's default relationship policies.

    Unverified classifications always receive conservative permissions.
    """

    if not contact.owner_verified:
        return RelationshipDecision(
            contact_id=contact.contact_id,
            relationship=RelationshipType.NEW_CONTACT,
            engagement_allowed=True,
            automatic_response_allowed=False,
            owner_review_required=True,
            reason="Contact classification has not been verified by Cole.",
        )

    policy = DEFAULT_POLICIES[contact.relationship]

    if contact.relationship == RelationshipType.NO_CONTACT:
        reason = "No Contact Protocol: automated engagement is prohibited."
    elif contact.relationship == RelationshipType.RESTRICTED:
        reason = "Restricted contact: owner review is required."
    else:
        reason = (
            f"Default policy applied for "
            f"{contact.relationship.value}."
        )

    return RelationshipDecision(
        contact_id=contact.contact_id,
        relationship=contact.relationship,
        engagement_allowed=policy["engagement_allowed"],
        automatic_response_allowed=policy["automatic_response_allowed"],
        owner_review_required=policy["owner_review_required"],
        reason=reason,
    )