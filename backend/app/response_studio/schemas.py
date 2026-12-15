from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.personality.schemas import (
    PersonalityType,
    ResponseIntent,
    ResponseSensitivity,
)


DraftStatus = Literal[
    "draft",
    "review_required",
    "archived",
]


class DraftCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_id: str = Field(min_length=1, max_length=100)
    personality: PersonalityType = PersonalityType.ARCHITECT
    intent: ResponseIntent = ResponseIntent.INFORM
    sensitivity: ResponseSensitivity = ResponseSensitivity.NORMAL

    objective: str = Field(min_length=3, max_length=500)
    owner_instruction: str | None = Field(
        default=None,
        max_length=1000,
    )

    @field_validator("contact_id", "objective", "owner_instruction")
    @classmethod
    def strip_text(cls, value):
        if value is None:
            return value

        cleaned = value.strip()

        if not cleaned:
            raise ValueError("This field cannot be empty.")

        return cleaned


class DraftUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_text: str = Field(min_length=1, max_length=10000)

    @field_validator("draft_text")
    @classmethod
    def validate_draft_text(cls, value: str) -> str:
        cleaned = value.strip()

        if not cleaned:
            raise ValueError("Draft text cannot be empty.")

        return cleaned


class DraftResponse(BaseModel):
    draft_id: str
    contact_id: str
    contact_name: str

    personality: PersonalityType
    intent: ResponseIntent
    sensitivity: ResponseSensitivity

    objective: str
    owner_instruction: str | None

    draft_text: str
    status: DraftStatus

    relationship: str
    owner_verified: bool
    owner_review_required: bool

    generation_method: str
    policy_version: str

    content_hash: str
    revision: int

    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None

    automatic_response_allowed: Literal[False] = False
    execution_authorized: Literal[False] = False


class DraftListResponse(BaseModel):
    drafts: list[DraftResponse]
    total: int


class DraftEventResponse(BaseModel):
    event_id: str
    draft_id: str | None
    event_type: str
    actor: str
    occurred_at: datetime
    revision: int | None
    content_hash: str | None
    character_count: int | None
    metadata: dict

    execution_authorized: Literal[False] = False


class DraftAuditResponse(BaseModel):
    draft_id: str
    events: list[DraftEventResponse]
    total: int
    execution_authorized: Literal[False] = False
