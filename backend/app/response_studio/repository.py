import hashlib
import json
import sqlite3
import uuid

from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.core.database import get_database_connection


GENERATION_METHOD = "metadata_template_v1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _content_hash(value: str) -> str:
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def _json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _decode_draft(row: sqlite3.Row) -> dict:
    result = dict(row)
    result["context_snapshot"] = json.loads(
        result.pop("context_snapshot_json")
    )
    return result


def _decode_event(row: sqlite3.Row) -> dict:
    result = dict(row)
    result["metadata"] = json.loads(
        result.pop("metadata_json")
    )
    return result


def get_connection() -> sqlite3.Connection:
    connection = get_database_connection(settings.database_path)

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS response_drafts (
            draft_id TEXT PRIMARY KEY,
            contact_id TEXT NOT NULL,
            contact_name TEXT NOT NULL,

            personality TEXT NOT NULL,
            intent TEXT NOT NULL,
            sensitivity TEXT NOT NULL,

            objective TEXT NOT NULL,
            owner_instruction TEXT,

            draft_text TEXT NOT NULL,
            status TEXT NOT NULL CHECK (
                status IN ('draft', 'review_required', 'archived')
            ),

            relationship TEXT NOT NULL,
            owner_verified INTEGER NOT NULL,
            owner_review_required INTEGER NOT NULL,

            generation_method TEXT NOT NULL,
            policy_version TEXT NOT NULL,

            context_snapshot_json TEXT NOT NULL,

            content_hash TEXT NOT NULL,
            revision INTEGER NOT NULL DEFAULT 1,

            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            archived_at TEXT,

            FOREIGN KEY(contact_id)
                REFERENCES contacts(contact_id)
        )
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS
        idx_response_drafts_contact
        ON response_drafts(contact_id, updated_at DESC)
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS
        idx_response_drafts_status
        ON response_drafts(status, updated_at DESC)
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS response_draft_events (
            event_id TEXT PRIMARY KEY,
            draft_id TEXT,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            occurred_at TEXT NOT NULL,

            revision INTEGER,
            content_hash TEXT,
            character_count INTEGER,

            metadata_json TEXT NOT NULL,

            FOREIGN KEY(draft_id)
                REFERENCES response_drafts(draft_id)
        )
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS
        idx_response_draft_events_draft
        ON response_draft_events(draft_id, occurred_at DESC)
        """
    )

    connection.commit()

    return connection


def _insert_event(
    connection: sqlite3.Connection,
    *,
    draft_id: str | None,
    event_type: str,
    actor: str,
    revision: int | None,
    content_hash: str | None,
    character_count: int | None,
    metadata: dict | None = None,
) -> dict:
    event_id = str(uuid.uuid4())
    occurred_at = _now()

    connection.execute(
        """
        INSERT INTO response_draft_events (
            event_id,
            draft_id,
            event_type,
            actor,
            occurred_at,
            revision,
            content_hash,
            character_count,
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_id,
            draft_id,
            event_type,
            actor,
            occurred_at,
            revision,
            content_hash,
            character_count,
            _json(metadata or {}),
        ),
    )

    return {
        "event_id": event_id,
        "draft_id": draft_id,
        "event_type": event_type,
        "actor": actor,
        "occurred_at": occurred_at,
        "revision": revision,
        "content_hash": content_hash,
        "character_count": character_count,
        "metadata": metadata or {},
    }


def create_draft(
    *,
    contact_id: str,
    contact_name: str,
    personality: str,
    intent: str,
    sensitivity: str,
    objective: str,
    owner_instruction: str | None,
    draft_text: str,
    status: str,
    relationship: str,
    owner_verified: bool,
    owner_review_required: bool,
    policy_version: str,
    context_snapshot: dict,
) -> dict:
    connection = get_connection()

    draft_id = str(uuid.uuid4())
    created_at = _now()
    digest = _content_hash(draft_text)

    try:
        connection.execute(
            """
            INSERT INTO response_drafts (
                draft_id,
                contact_id,
                contact_name,
                personality,
                intent,
                sensitivity,
                objective,
                owner_instruction,
                draft_text,
                status,
                relationship,
                owner_verified,
                owner_review_required,
                generation_method,
                policy_version,
                context_snapshot_json,
                content_hash,
                revision,
                created_at,
                updated_at,
                archived_at
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, 1, ?, ?, NULL
            )
            """,
            (
                draft_id,
                contact_id,
                contact_name,
                personality,
                intent,
                sensitivity,
                objective,
                owner_instruction,
                draft_text,
                status,
                relationship,
                int(owner_verified),
                int(owner_review_required),
                GENERATION_METHOD,
                policy_version,
                _json(context_snapshot),
                digest,
                created_at,
                created_at,
            ),
        )

        _insert_event(
            connection,
            draft_id=draft_id,
            event_type="generated",
            actor="owner",
            revision=1,
            content_hash=digest,
            character_count=len(draft_text),
            metadata={
                "generation_method": GENERATION_METHOD,
                "status": status,
            },
        )

        connection.commit()

        row = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        return _decode_draft(row)

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def record_blocked_attempt(
    *,
    contact_id: str,
    relationship: str,
    reason: str,
) -> dict:
    connection = get_connection()

    try:
        event = _insert_event(
            connection,
            draft_id=None,
            event_type="generation_blocked",
            actor="owner",
            revision=None,
            content_hash=None,
            character_count=None,
            metadata={
                "contact_id": contact_id,
                "relationship": relationship,
                "reason": reason,
            },
        )

        connection.commit()
        return event

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_draft(draft_id: str) -> dict | None:
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        return _decode_draft(row) if row else None

    finally:
        connection.close()


def list_drafts(
    *,
    status: str | None = None,
    contact_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    connection = get_connection()

    try:
        conditions = []
        parameters: list = []

        if status is not None:
            conditions.append("status = ?")
            parameters.append(status)

        if contact_id is not None:
            conditions.append("contact_id = ?")
            parameters.append(contact_id)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        total = connection.execute(
            f"SELECT COUNT(*) FROM response_drafts {where_clause}",
            parameters,
        ).fetchone()[0]

        rows = connection.execute(
            f"""
            SELECT * FROM response_drafts
            {where_clause}
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset),
        ).fetchall()

        return {
            "drafts": [_decode_draft(row) for row in rows],
            "total": int(total),
        }

    finally:
        connection.close()


def update_draft(
    draft_id: str,
    *,
    draft_text: str,
) -> dict | None:
    connection = get_connection()

    digest = _content_hash(draft_text)
    updated_at = _now()

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        if row is None:
            connection.rollback()
            return None

        if row["status"] == "archived":
            connection.rollback()
            raise ValueError("Archived drafts cannot be edited.")

        revision = int(row["revision"]) + 1

        connection.execute(
            """
            UPDATE response_drafts
            SET
                draft_text = ?,
                content_hash = ?,
                revision = ?,
                updated_at = ?
            WHERE draft_id = ?
            """,
            (
                draft_text,
                digest,
                revision,
                updated_at,
                draft_id,
            ),
        )

        _insert_event(
            connection,
            draft_id=draft_id,
            event_type="edited",
            actor="owner",
            revision=revision,
            content_hash=digest,
            character_count=len(draft_text),
        )

        connection.commit()

        updated = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        return _decode_draft(updated)

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def archive_draft(draft_id: str) -> dict | None:
    connection = get_connection()
    archived_at = _now()

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        if row is None:
            connection.rollback()
            return None

        if row["status"] == "archived":
            connection.rollback()
            return _decode_draft(row)

        connection.execute(
            """
            UPDATE response_drafts
            SET status = 'archived',
                archived_at = ?,
                updated_at = ?
            WHERE draft_id = ?
            """,
            (archived_at, archived_at, draft_id),
        )

        _insert_event(
            connection,
            draft_id=draft_id,
            event_type="archived",
            actor="owner",
            revision=int(row["revision"]),
            content_hash=row["content_hash"],
            character_count=len(row["draft_text"]),
        )

        connection.commit()

        archived = connection.execute(
            """
            SELECT * FROM response_drafts
            WHERE draft_id = ?
            """,
            (draft_id,),
        ).fetchone()

        return _decode_draft(archived)

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def list_draft_events(
    draft_id: str,
) -> list[dict]:
    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT * FROM response_draft_events
            WHERE draft_id = ?
            ORDER BY occurred_at DESC, event_id DESC
            """,
            (draft_id,),
        ).fetchall()

        return [_decode_event(row) for row in rows]

    finally:
        connection.close()
