from typing import Literal

from pydantic import BaseModel, ConfigDict


class ActivityEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    source: Literal["approvals", "whatsapp"]
    event_type: str
    occurred_at: str
    recorded_at: str
    actor: str
    summary: str
    status: str | None = None
    reference_id: str | None = None
    execution_authorized: Literal[False] = False


class ActivityListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    events: list[ActivityEvent]
    total: int
    limit: int
    offset: int
