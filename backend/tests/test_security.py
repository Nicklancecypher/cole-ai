import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.security import verify_owner_token


def test_valid_owner_token_is_accepted():
    verify_owner_token(
        settings.owner_api_token.get_secret_value()
    )


def test_missing_owner_token_is_rejected():
    with pytest.raises(HTTPException) as exc_info:
        verify_owner_token()

    assert exc_info.value.status_code == 401


def test_invalid_owner_token_is_rejected():
    with pytest.raises(HTTPException) as exc_info:
        verify_owner_token("incorrect-token")

    assert exc_info.value.status_code == 401