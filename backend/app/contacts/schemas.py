
import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.intelligence.relationships import RelationshipType


class ContactCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=100)
    phone_number: str = Field(min_length=7, max_length=20)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Display name cannot be empty.")
        return value

    @field_validator("phone_number")
    @classmethod
    def normalize_phone_number(cls, value: str) -> str:
        value = re.sub(r"[\s\-()]", "", value.strip())

        if not re.fullmatch(r"\+?[1-9]\d{6,14}", value):
            raise ValueError("Invalid phone number format.")

        return value


class ContactClassification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relationship: RelationshipType


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    contact_id: str
    display_name: str
    phone_number: str
    relationship: RelationshipType
    owner_verified: bool
    created_at: datetime


class ContactDecisionResponse(BaseModel):
    contact_id: str
    relationship: RelationshipType
    engagement_allowed: bool
    automatic_response_allowed: bool
    owner_review_required: bool
    reason: str
