from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.activity.schemas import ActivityListResponse
from app.activity.service import get_activity
from app.core.security import verify_owner_token


router = APIRouter(
    prefix="/activity",
    tags=["Activity & Audit"],
    dependencies=[Depends(verify_owner_token)],
)


@router.get("", response_model=ActivityListResponse)
def read_activity(
    source: Literal["all", "approvals", "whatsapp"] = Query(default="all"),
    event_type: str | None = Query(default=None, min_length=2, max_length=64),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ActivityListResponse:
    return get_activity(
        source=source,
        event_type=event_type,
        limit=limit,
        offset=offset,
    )
