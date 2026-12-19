from datetime import datetime, timezone

from sqlalchemy import text

from app.core.database import (
    database_connection,
    database_transaction,
)


_CREATE_WHATSAPP_EVENTS_TABLE = text(
    """
    CREATE TABLE IF NOT EXISTS whatsapp_message_events (
        message_id TEXT PRIMARY KEY,
        sender_id TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        message_type TEXT NOT NULL,
        phone_number_id TEXT,
        contact_id TEXT,
        contact_matched BOOLEAN NOT NULL,
        relationship TEXT NOT NULL,
        engagement_allowed BOOLEAN NOT NULL,
        relationship_automatic_response_allowed BOOLEAN NOT NULL,
        owner_review_required BOOLEAN NOT NULL,
        outbound_execution_authorized BOOLEAN NOT NULL DEFAULT FALSE,
        processing_outcome TEXT NOT NULL CHECK (
            processing_outcome IN (
                'accepted',
                'review_required',
                'engagement_blocked'
            )
        ),
        created_at TEXT NOT NULL
    )
    """
)


def _ensure_table(connection) -> None:
    connection.execute(_CREATE_WHATSAPP_EVENTS_TABLE)


def ensure_table_exists() -> None:
    """Ensure the WhatsApp event table exists in the shared database."""

    with database_transaction() as connection:
        _ensure_table(connection)


def _event_to_dict(row) -> dict | None:
    if row is None:
        return None

    event = dict(row)

    for field in (
        "contact_matched",
        "engagement_allowed",
        "relationship_automatic_response_allowed",
        "owner_review_required",
        "outbound_execution_authorized",
    ):
        event[field] = bool(event[field])

    return event


def create_message_event(
    *,
    message_id: str,
    sender_id: str,
    timestamp: str,
    message_type: str,
    phone_number_id: str | None,
    contact_id: str | None,
    contact_matched: bool,
    relationship: str,
    engagement_allowed: bool,
    relationship_automatic_response_allowed: bool,
    owner_review_required: bool,
    outbound_execution_authorized: bool,
    processing_outcome: str,
    created_at: str | None = None,
) -> bool:
    """
    Persist an incoming WhatsApp event.

    Returns True when a new event is inserted.
    Returns False when the message ID already exists.

    Incoming event persistence never authorizes outbound execution.
    """

    if outbound_execution_authorized:
        raise ValueError(
            "WhatsApp message events cannot authorize outbound execution."
        )

    created_at = created_at or datetime.now(timezone.utc).isoformat()

    with database_transaction() as connection:
        _ensure_table(connection)

        result = connection.execute(
            text(
                """
                INSERT INTO whatsapp_message_events (
                    message_id,
                    sender_id,
                    "timestamp",
                    message_type,
                    phone_number_id,
                    contact_id,
                    contact_matched,
                    relationship,
                    engagement_allowed,
                    relationship_automatic_response_allowed,
                    owner_review_required,
                    outbound_execution_authorized,
                    processing_outcome,
                    created_at
                )
                VALUES (
                    :message_id,
                    :sender_id,
                    :timestamp,
                    :message_type,
                    :phone_number_id,
                    :contact_id,
                    :contact_matched,
                    :relationship,
                    :engagement_allowed,
                    :relationship_automatic_response_allowed,
                    :owner_review_required,
                    :outbound_execution_authorized,
                    :processing_outcome,
                    :created_at
                )
                ON CONFLICT(message_id) DO NOTHING
                """
            ),
            {
                "message_id": message_id,
                "sender_id": sender_id,
                "timestamp": timestamp,
                "message_type": message_type,
                "phone_number_id": phone_number_id,
                "contact_id": contact_id,
                "contact_matched": contact_matched,
                "relationship": relationship,
                "engagement_allowed": engagement_allowed,
                "relationship_automatic_response_allowed": (
                    relationship_automatic_response_allowed
                ),
                "owner_review_required": owner_review_required,
                "outbound_execution_authorized": False,
                "processing_outcome": processing_outcome,
                "created_at": created_at,
            },
        )

        return result.rowcount == 1

def get_message_event(message_id: str) -> dict | None:
    # Ensure the table exists before opening the read connection.
    with database_transaction() as connection:
        _ensure_table(connection)

    with database_connection() as connection:
        row = connection.execute(
            text(
                """
                SELECT *
                FROM whatsapp_message_events
                WHERE message_id = :message_id
                """
            ),
            {"message_id": message_id},
        ).mappings().first()

        return _event_to_dict(row)
