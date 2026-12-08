import json
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class ApprovalSensitivity(StrEnum):
    ROUTINE = "routine"
    SENSITIVE = "sensitive"
    HIGH_IMPACT = "high_impact"
    CRITICAL = "critical"


class ApprovalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_.-]*$",
    )
    source: str = Field(
        min_length=2,
        max_length=50,
        pattern=r"^[a-z][a-z0-9_.-]*$",
    )
    sensitivity: ApprovalSensitivity
    payload: dict[str, Any]
    expires_in_seconds: int = Field(
        default=3600,
        ge=60,
        le=604800,
    )

    @field_validator("payload")
    @classmethod
    def validate_json_payload(cls, value: dict[str, Any]) -> dict[str, Any]:
        try:
            json.dumps(
                value,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
        except (TypeError, ValueError) as exc:
            raise ValueError("Payload must contain valid JSON data.") from exc

        return value


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    expected_payload_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$",
    )
    reason: str | None = Field(
        default=None,
        max_length=1000,
    )


class ApprovalCancel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(
        default=None,
        max_length=1000,
    )


class ApprovalResponse(BaseModel):
    request_id: str
    action_type: str
    source: str
    sensitivity: ApprovalSensitivity
    payload: dict[str, Any]
    payload_hash: str
    status: ApprovalStatus
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None
    decision_reason: str | None
    decision_actor: str | None
    execution_authorized: Literal[False] = False


class ApprovalListResponse(BaseModel):
    approvals: list[ApprovalResponse]
    total: int