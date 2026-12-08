import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.approvals import repository
from app.approvals.schemas import (
    ApprovalCreate,
    ApprovalResponse,
)
from app.approvals.repository import (
    calculate_payload_hash,
    canonicalize_payload,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(value: datetime) -> str:
    return value.isoformat()


def _to_response(record: dict[str, Any]) -> ApprovalResponse:
    return ApprovalResponse(
        request_id=record["request_id"],
        action_type=record["action_type"],
        source=record["source"],
        sensitivity=record["sensitivity"],
        payload=json.loads(record["payload_json"]),
        payload_hash=record["payload_hash"],
        status=record["status"],
        created_at=record["created_at"],
        expires_at=record["expires_at"],
        decided_at=record["decided_at"],
        decision_reason=record["decision_reason"],
        decision_actor=record["decision_actor"],
        execution_authorized=False,
    )


def create_approval(data: ApprovalCreate) -> ApprovalResponse:
    now = _now()
    expires_at = now + timedelta(seconds=data.expires_in_seconds)

    payload_json = canonicalize_payload(data.payload)
    payload_hash = calculate_payload_hash(payload_json)

    record = repository.create_approval_request(
        request_id=str(uuid.uuid4()),
        action_type=data.action_type,
        payload_json=payload_json,
        payload_hash=payload_hash,
        source=data.source,
        sensitivity=data.sensitivity.value,
        created_at=_to_iso(now),
        expires_at=_to_iso(expires_at),
    )

    return _to_response(record)


def get_approval(request_id: str) -> ApprovalResponse:
    now = _to_iso(_now())
    repository.expire_pending_requests(now)

    record = repository.get_approval_request(request_id)

    if record is None:
        raise repository.ApprovalNotFoundError(request_id)

    return _to_response(record)


def list_approvals(
    *,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[ApprovalResponse], int]:
    repository.expire_pending_requests(_to_iso(_now()))

    records, total = repository.list_approval_requests(
        status=status,
        limit=limit,
        offset=offset,
    )

    return [_to_response(record) for record in records], total


def decide_approval(
    *,
    request_id: str,
    decision: str,
    expected_payload_hash: str,
    reason: str | None,
) -> ApprovalResponse:
    record = repository.decide_approval_request(
        request_id=request_id,
        decision=decision,
        expected_payload_hash=expected_payload_hash,
        reason=reason,
        now=_to_iso(_now()),
    )

    return _to_response(record)


def cancel_approval(
    *,
    request_id: str,
    reason: str | None,
) -> ApprovalResponse:
    record = repository.cancel_approval_request(
        request_id=request_id,
        reason=reason,
        now=_to_iso(_now()),
    )

    return _to_response(record)


def get_approval_audit(request_id: str) -> list[dict[str, Any]]:
    # Ensure the requested approval actually exists.
    repository_record = repository.get_approval_request(request_id)

    if repository_record is None:
        raise repository.ApprovalNotFoundError(request_id)

    events = repository.get_approval_audit_events(request_id)

    for event in events:
        event["details"] = json.loads(event.pop("details_json"))

    return events