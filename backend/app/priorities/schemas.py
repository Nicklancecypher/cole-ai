from datetime import datetime
from enum import Enum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.intelligence.relationships import RelationshipType


class PriorityLevel(str, Enum):
    P0 = "p0"
    P1 = "p1"
    P2 = "p2"
    P3 = "p3"


class SensitivityLevel(str, Enum):
    NORMAL = "normal"
    PERSONAL = "personal"
    LEGAL = "legal"
    FINANCIAL = "financial"
    SAFETY = "safety"
    SECURITY = "security"


class PriorityAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=500)

    urgency: int = Field(ge=0, le=5)
    importance: int = Field(ge=0, le=5)
    consequence: int = Field(ge=0, le=5)

    deadline_at: datetime | None = None

    sensitivity: SensitivityLevel = SensitivityLevel.NORMAL

    source_reliability: int = Field(default=2, ge=0, le=5)

    evidence: list[str] = Field(
        default_factory=list,
        max_length=10,
    )

    contact_id: str | None = Field(
        default=None,
        max_length=100,
    )

    @field_validator("item_id", "summary", "contact_id")
    @classmethod
    def clean_text_fields(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty.")

        return value

    @field_validator("evidence")
    @classmethod
    def clean_evidence(cls, values: list[str]) -> list[str]:
        cleaned = []

        for value in values:
            value = value.strip()

            if not value:
                raise ValueError(
                    "Evidence entries cannot be empty."
                )

            if len(value) > 500:
                raise ValueError(
                    "Evidence entries cannot exceed 500 characters."
                )

            cleaned.append(value)

        return cleaned

    @field_validator("deadline_at")
    @classmethod
    def require_timezone_aware_deadline(cls, value):
        if value is not None and (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(
                "Deadline must include a timezone."
            )

        return value


class PriorityFactor(BaseModel):
    name: str
    value: int
    weight: int
    contribution: int
    explanation: str


class PriorityAssessmentResponse(BaseModel):
    assessment_id: str
    item_id: str
    summary: str

    priority: PriorityLevel
    score: int = Field(ge=0, le=100)

    confidence: int = Field(ge=0, le=100)
    confidence_explanation: str

    sensitivity: SensitivityLevel

    assessed_at: datetime
    deadline_status: str

    factors: list[PriorityFactor]
    reasoning: list[str]

    escalation_recommended: bool
    escalation_reasons: list[str]

    owner_review_required: bool

    contact_id: str | None
    relationship: RelationshipType | None

    engagement_allowed: bool | None
    automatic_response_allowed: bool | None

    policy_version: str