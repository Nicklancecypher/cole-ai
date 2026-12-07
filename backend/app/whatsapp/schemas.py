
from pydantic import BaseModel, ConfigDict, Field

from typing import Literal

from app.intelligence.relationships import RelationshipType


class NormalizedWhatsAppMessage(BaseModel):
    """Internal representation of an incoming WhatsApp message."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1)
    sender_id: str = Field(min_length=1)
    timestamp: str = Field(min_length=1)
    message_type: str = Field(min_length=1)
    text: str | None = None
    phone_number_id: str | None = None


class IncomingMessageDecision(BaseModel):
    """Relationship-policy result for an incoming WhatsApp message."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    contact_id: str | None = None
    contact_matched: bool

    relationship: RelationshipType
    engagement_allowed: bool
    relationship_automatic_response_allowed: bool
    owner_review_required: bool
    reason: str

    # M05 does not authorize outbound execution.
    outbound_execution_authorized: Literal[False] = False


class IncomingMessageProcessingResult(BaseModel):
    """Result of processing and persisting an incoming message."""

    model_config = ConfigDict(extra="forbid")

    message_id: str
    event_created: bool
    duplicate: bool

    contact_id: str | None = None
    relationship: RelationshipType
    engagement_allowed: bool
    relationship_automatic_response_allowed: bool
    owner_review_required: bool

    processing_outcome: Literal[
        "accepted",
        "review_required",
        "engagement_blocked",
    ]

    # This remains false throughout M05.
    outbound_execution_authorized: Literal[False] = False
