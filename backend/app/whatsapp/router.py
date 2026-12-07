
import hashlib
import hmac
import json
import secrets

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.core.config import settings
from app.whatsapp import service as whatsapp_service
from app.whatsapp.normalization import normalize_whatsapp_payload

router = APIRouter(
    prefix="/webhooks/whatsapp",
    tags=["WhatsApp Webhooks"],
)

MAX_WEBHOOK_BODY_BYTES = 1024 * 1024


@router.get("", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    verify_token: str | None = Query(
        default=None,
        alias="hub.verify_token",
    ),
    challenge: str | None = Query(
        default=None,
        alias="hub.challenge",
    ),
):
    """Verify Meta's webhook subscription challenge."""

    configured_token = settings.whatsapp_verify_token

    if configured_token is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="WhatsApp webhook verification is not configured.",
        )

    if (
        mode != "subscribe"
        or verify_token is None
        or challenge is None
        or not secrets.compare_digest(
            verify_token,
            configured_token.get_secret_value(),
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="WhatsApp webhook verification failed.",
        )

    return PlainTextResponse(content=challenge)


@router.post("")
async def receive_whatsapp_webhook(request: Request):
    """Authenticate, validate and process an incoming Meta webhook."""

    app_secret = settings.whatsapp_app_secret

    if app_secret is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="WhatsApp webhook signature validation is not configured.",
        )

    signature = request.headers.get("X-Hub-Signature-256")

    if (
        signature is None
        or len(signature) != 71
        or not signature.startswith("sha256=")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )

    content_length = request.headers.get("Content-Length")

    if content_length is not None:
        try:
            declared_size = int(content_length)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header.",
            ) from None

        if declared_size < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header.",
            )

        if declared_size > MAX_WEBHOOK_BODY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Webhook payload exceeds the permitted size.",
            )

    # Enforce the limit while streaming, including requests without
    # a Content-Length header.
    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_WEBHOOK_BODY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Webhook payload exceeds the permitted size.",
            )

        body.extend(chunk)

    raw_body = bytes(body)

    expected_digest = hmac.new(
        app_secret.get_secret_value().encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    expected_signature = f"sha256={expected_digest}"

    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )

    try:
        payload = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook JSON payload.",
        ) from None

    if (
        not isinstance(payload, dict)
        or payload.get("object") != "whatsapp_business_account"
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unexpected webhook object.",
        )

    try:
        messages = normalize_whatsapp_payload(payload)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid WhatsApp webhook structure.",
        ) from None

    # Persistence failures intentionally propagate as server errors.
    # Meta must be able to retry an event that was not safely persisted.
    results = [
        whatsapp_service.process_incoming_message(message)
        for message in messages
    ]

    created_count = sum(
        result.event_created for result in results
    )

    duplicate_count = sum(
        result.duplicate for result in results
    )

    return {
        "status": "accepted",
        "message_count": len(messages),
        "created_count": created_count,
        "duplicate_count": duplicate_count,
    }
