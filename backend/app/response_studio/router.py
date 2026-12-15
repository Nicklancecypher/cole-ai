from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import verify_owner_token
from app.contacts.service import ContactNotFoundError

from app.response_studio import service
from app.response_studio.schemas import (
    DraftAuditResponse,
    DraftCreate,
    DraftListResponse,
    DraftResponse,
    DraftStatus,
    DraftUpdate,
)


router = APIRouter(
    prefix="/response-studio",
    tags=["Response Studio"],
    dependencies=[Depends(verify_owner_token)],
)


@router.post(
    "/drafts",
    response_model=DraftResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_response_draft(data: DraftCreate):
    try:
        return service.generate_response_draft(data)

    except ContactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contact not found.",
        )

    except service.DraftGenerationBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )


@router.get(
    "/drafts",
    response_model=DraftListResponse,
)
def list_response_drafts(
    draft_status: Annotated[
        DraftStatus | None,
        Query(alias="status"),
    ] = None,
    contact_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return service.retrieve_drafts(
        status=draft_status,
        contact_id=contact_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/drafts/{draft_id}/audit",
    response_model=DraftAuditResponse,
)
def get_response_draft_audit(draft_id: str):
    try:
        return service.retrieve_draft_audit(draft_id)

    except service.DraftNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Draft not found.",
        )


@router.get(
    "/drafts/{draft_id}",
    response_model=DraftResponse,
)
def get_response_draft(draft_id: str):
    try:
        return service.retrieve_draft(draft_id)

    except service.DraftNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Draft not found.",
        )


@router.patch(
    "/drafts/{draft_id}",
    response_model=DraftResponse,
)
def update_response_draft(
    draft_id: str,
    data: DraftUpdate,
):
    try:
        return service.edit_draft(draft_id, data)

    except service.DraftNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Draft not found.",
        )

    except service.ArchivedDraftError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.post(
    "/drafts/{draft_id}/archive",
    response_model=DraftResponse,
)
def archive_response_draft(draft_id: str):
    try:
        return service.archive_response_draft(draft_id)

    except service.DraftNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Draft not found.",
        )
