import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from .config import settings


def verify_owner_token(
    token: Annotated[str | None, Header(alias="X-COLE-OWNER-TOKEN")] = None,
) -> None:
    """Verify that the request was authorized by the owner."""

    if token is None or not secrets.compare_digest(
        token,
        settings.owner_api_token.get_secret_value(),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing owner credentials.",
        )