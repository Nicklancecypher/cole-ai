from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.approvals import repository, service
from app.approvals.schemas import (
    ApprovalCancel,
    ApprovalCreate,
    ApprovalDecision,
    ApprovalListResponse,
    ApprovalResponse,
    ApprovalStatus,
)
from app.core.security import verify_owner_token


router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
    dependencies=[Depends(verify_owner_token)],
)


@router.post(
    "",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approval_request(data: ApprovalCreate):
    return service.create_approval(data)


@router.get(
    "",
    response_model=ApprovalListResponse,
)
def list_approval_requests(
    approval_status: Annotated[
        ApprovalStatus | None,
        Query(alias="status"),
    ] = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    approvals, total = service.list_approvals(
        status=approval_status.value if approval_status else None,
        limit=limit,
        offset=offset,
    )

    return {
        "approvals": approvals,
        "total": total,
    }


@router.get(
    "/{request_id}",
    response_model=ApprovalResponse,
)
def get_approval_request(request_id: str):
    try:
        return service.get_approval(request_id)
    except repository.ApprovalNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )


@router.post(
    "/{request_id}/decision",
    response_model=ApprovalResponse,
)
def decide_approval_request(
    request_id: str,
    data: ApprovalDecision,
):
    try:
        return service.decide_approval(
            request_id=request_id,
            decision=data.decision,
            expected_payload_hash=data.expected_payload_hash,
            reason=data.reason,
        )
    except repository.ApprovalNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )
    except repository.ApprovalExpiredError:
        raise HTTPException(
            status_code=410,
            detail="Approval request has expired.",
        )
    except repository.ApprovalIntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Approval payload integrity verification failed.",
        )
    except repository.ApprovalStateConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )


@router.post(
    "/{request_id}/cancel",
    response_model=ApprovalResponse,
)
def cancel_approval_request(
    request_id: str,
    data: ApprovalCancel,
):
    try:
        return service.cancel_approval(
            request_id=request_id,
            reason=data.reason,
        )
    except repository.ApprovalNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )
    except repository.ApprovalExpiredError:
        raise HTTPException(
            status_code=410,
            detail="Approval request has expired.",
        )
    except repository.ApprovalStateConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )


@router.get("/{request_id}/audit")
def get_approval_audit(request_id: str):
    try:
        return service.get_approval_audit(request_id)
    except repository.ApprovalNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )