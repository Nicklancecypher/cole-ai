from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PersonalityType(str, Enum):
    ARCHITECT = "architect"
    COMPANION = "companion"
    COMMUNITY = "community"
    NEGOTIATOR = "negotiator"
    BANTER = "banter"
    CHAOS = "chaos"
    GATEKEEPER = "gatekeeper"


class ResponseIntent(str, Enum):
    INFORM = "inform"
    ADVISE = "advise"
    QUESTION = "question"
    CHALLENGE = "challenge"
    ACKNOWLEDGE = "acknowledge"
    DECLINE = "decline"


class ResponseSensitivity(str, Enum):
    NORMAL = "normal"
    PERSONAL = "personal"
    LEGAL = "legal"
    FINANCIAL = "financial"
    SAFETY = "safety"
    SECURITY = "security"


class ResponseStatus(str, Enum):
    READY = "ready"
    REVIEW_REQUIRED = "review_required"
    BLOCKED = "blocked"


class ResponsePlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=5000)
    personality: PersonalityType = PersonalityType.ARCHITECT
    intent: ResponseIntent = ResponseIntent.INFORM
    sensitivity: ResponseSensitivity = ResponseSensitivity.NORMAL
    contact_id: str | None = Field(default=None, max_length=100)
    context: list[str] = Field(default_factory=list, max_length=10)
    owner_instruction: str | None = Field(default=None, max_length=1000)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        return value

    @field_validator("context")
    @classmethod
    def validate_context(cls, values: list[str]) -> list[str]:
        cleaned = []
        for value in values:
            value = value.strip()
            if not value:
                raise ValueError("Context entries cannot be empty.")
            cleaned.append(value)
        return cleaned

    @field_validator("owner_instruction")
    @classmethod
    def clean_owner_instruction(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Owner instruction cannot be empty.")
        return value


class PersonalityProfileResponse(BaseModel):
    personality: PersonalityType
    description: str
    communication_style: str
    warmth: int = Field(ge=1, le=5)
    directness: int = Field(ge=1, le=5)
    formality: int = Field(ge=1, le=5)
    humour: int = Field(ge=1, le=5)


class ResponseTone(BaseModel):
    warmth: int = Field(ge=1, le=5)
    directness: int = Field(ge=1, le=5)
    formality: int = Field(ge=1, le=5)
    humour: int = Field(ge=1, le=5)


class ResponsePlanResponse(BaseModel):
    plan_id: str
    created_at: datetime
    personality: PersonalityType
    intent: ResponseIntent
    sensitivity: ResponseSensitivity
    status: ResponseStatus
    strategy: str
    tone: ResponseTone
    communication_constraints: list[str]
    response_guidance: list[str]
    relationship: str | None = None
    engagement_allowed: bool
    owner_review_required: bool
    automatic_response_allowed: bool = False
    execution_authorized: bool = False
    policy_version: str
