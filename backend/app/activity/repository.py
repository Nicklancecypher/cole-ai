import hashlib

from sqlalchemy import text

from app.approvals import repository as approvals_repository
from app.core.database import database_connection
from app.whatsapp import repository as whatsapp_repository

from app.activity.schemas import ActivityEvent


_ACTIVITY_QUERY = text(
    """
    SELECT
        event_id,
        source,
        event_type,
        occurred_at,
        recorded_at,
        actor,
        summary,
        status,
        reference_id
    FROM (
        SELECT
            CAST(a.event_id AS TEXT) AS event_id,
            'approvals' AS source,
            a.event_type AS event_type,
            a.occurred_at AS occurred_at,
            a.occurred_at AS recorded_at,
            a.actor AS actor,
            CASE a.event_type
                WHEN 'created' THEN 'Approval request created'
                WHEN 'approved' THEN 'Approval request approved'
                WHEN 'rejected' THEN 'Approval request rejected'
                WHEN 'cancelled' THEN 'Approval request cancelled'
                WHEN 'expired' THEN 'Approval request expired'
                ELSE 'Approval lifecycle event recorded'
            END AS summary,
            a.event_type AS status,
            CAST(a.approval_id AS TEXT) AS reference_id
        FROM approval_audit_events AS a

        UNION ALL

        SELECT
            'wa:' || w.message_id AS event_id,
            'whatsapp' AS source,
            CASE w.processing_outcome
                WHEN 'accepted' THEN 'message_accepted'
                WHEN 'review_required' THEN 'message_review_required'
                WHEN 'engagement_blocked' THEN 'message_engagement_blocked'
                ELSE 'message_processed'
            END AS event_type,
            CAST(w.timestamp AS TEXT) AS occurred_at,
            CAST(w.created_at AS TEXT) AS recorded_at,
            'WhatsApp webhook' AS actor,
            CASE w.processing_outcome
                WHEN 'accepted' THEN 'Incoming WhatsApp message processed'
                WHEN 'review_required' THEN 'Incoming WhatsApp message flagged for owner review'
                WHEN 'engagement_blocked' THEN 'Incoming WhatsApp message blocked by relationship policy'
                ELSE 'Incoming WhatsApp event processed'
            END AS summary,
            w.processing_outcome AS status,
            NULL AS reference_id
        FROM whatsapp_message_events AS w
    )
    WHERE (:source_filter IS NULL OR source = :source_filter)
      AND (:event_type IS NULL OR event_type = :event_type)
    ORDER BY recorded_at DESC, event_id DESC
    LIMIT :limit OFFSET :offset
    """
)


_ACTIVITY_COUNT_QUERY = text(
    """
    SELECT COUNT(*)
    FROM (
        SELECT
            'approvals' AS source,
            a.event_type AS event_type
        FROM approval_audit_events AS a

        UNION ALL

        SELECT
            'whatsapp' AS source,
            CASE w.processing_outcome
                WHEN 'accepted' THEN 'message_accepted'
                WHEN 'review_required' THEN 'message_review_required'
                WHEN 'engagement_blocked' THEN 'message_engagement_blocked'
                ELSE 'message_processed'
            END AS event_type
        FROM whatsapp_message_events AS w
    )
    WHERE (:source_filter IS NULL OR source = :source_filter)
      AND (:event_type IS NULL OR event_type = :event_type)
    """
)


def _ensure_event_tables_exist() -> None:
    # WhatsApp owns initialization of its own table.
    whatsapp_repository.ensure_table_exists()

    # Approval repository is not yet migrated to SQLAlchemy.
    # Retain its existing initializer during this migration stage.
    approvals_connection = approvals_repository.get_connection()
    approvals_connection.close()


def _to_public_event(row) -> ActivityEvent:
    internal_event_id = str(row["event_id"])

    if row["source"] == "whatsapp":
        opaque_event_id = "wa_" + hashlib.sha256(
            internal_event_id.encode("utf-8")
        ).hexdigest()[:20]
        reference_id = None
    else:
        opaque_event_id = internal_event_id
        reference_id = row["reference_id"]

    return ActivityEvent(
        event_id=opaque_event_id,
        source=row["source"],
        event_type=row["event_type"],
        occurred_at=str(row["occurred_at"]),
        recorded_at=str(row["recorded_at"]),
        actor=str(row["actor"]),
        summary=str(row["summary"]),
        status=row["status"],
        reference_id=reference_id,
        execution_authorized=False,
    )


def list_activity(
    *,
    source: str = "all",
    event_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    _ensure_event_tables_exist()

    source_filter = None if source == "all" else source

    parameters = {
        "source_filter": source_filter,
        "event_type": event_type,
        "limit": limit,
        "offset": offset,
    }

    with database_connection() as connection:
        total = connection.execute(
            _ACTIVITY_COUNT_QUERY,
            parameters,
        ).scalar_one()

        rows = connection.execute(
            _ACTIVITY_QUERY,
            parameters,
        ).mappings().all()

        events = [_to_public_event(row) for row in rows]

    return {
        "events": events,
        "total": int(total),
        "limit": limit,
        "offset": offset,
    }