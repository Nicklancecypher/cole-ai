from app.activity import repository
from app.activity.schemas import ActivityListResponse


def get_activity(
    *,
    source: str = "all",
    event_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> ActivityListResponse:
    result = repository.list_activity(
        source=source,
        event_type=event_type,
        limit=limit,
        offset=offset,
    )
    return ActivityListResponse(**result)
