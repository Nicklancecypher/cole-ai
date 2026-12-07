
import sqlite3
from datetime import datetime, timezone

from app.core.config import settings


def get_connection() -> sqlite3.Connection:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(settings.database_path))
    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS whatsapp_message_events (
            message_id TEXT PRIMARY KEY,
            sender_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            message_type TEXT NOT NULL,
            phone_number_id TEXT,
            contact_id TEXT,
            contact_matched INTEGER NOT NULL,
            relationship TEXT NOT NULL,
            engagement_allowed INTEGER NOT NULL,
            relationship_automatic_response_allowed INTEGER NOT NULL,
            owner_review_required INTEGER NOT NULL,
            outbound_execution_authorized INTEGER NOT NULL DEFAULT 0,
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

    connection.commit()
    return connection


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
) -> bool:
    """
    Persist an incoming WhatsApp event.

    Returns True when a new event is inserted.
    Returns False when the message ID already exists.
    """
    if outbound_execution_authorized:
        raise ValueError(
            "WhatsApp message events cannot authorize outbound execution."
        )

    created_at = datetime.now(timezone.utc).isoformat()
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO whatsapp_message_events (
                message_id,
                sender_id,
                timestamp,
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
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(message_id) DO NOTHING
            """,
            (
                message_id,
                sender_id,
                timestamp,
                message_type,
                phone_number_id,
                contact_id,
                int(contact_matched),
                relationship,
                int(engagement_allowed),
                int(relationship_automatic_response_allowed),
                int(owner_review_required),
                int(outbound_execution_authorized),
                processing_outcome,
                created_at,
            ),
        )

        connection.commit()
        return cursor.rowcount == 1

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_message_event(message_id: str) -> dict | None:
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT * FROM whatsapp_message_events
            WHERE message_id = ?
            """,
            (message_id,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()
