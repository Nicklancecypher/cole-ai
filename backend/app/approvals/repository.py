import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings


class ApprovalNotFoundError(Exception):
    pass


class ApprovalStateConflictError(Exception):
    pass


class ApprovalExpiredError(Exception):
    pass


class ApprovalIntegrityError(Exception):
    pass


def canonicalize_payload(payload: dict[str, Any]) -> str:
    """Serialize a payload deterministically for integrity verification."""

    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def calculate_payload_hash(payload_json: str) -> str:
    return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()


def get_connection() -> sqlite3.Connection:
    """Open the shared COLE AI database and ensure approval tables exist."""

    database_path: Path = settings.database_path
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        database_path,
        timeout=10,
    )
    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS approval_requests (
            request_id TEXT PRIMARY KEY,
            action_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            source TEXT NOT NULL,
            sensitivity TEXT NOT NULL CHECK (
                sensitivity IN (
                    'routine',
                    'sensitive',
                    'high_impact',
                    'critical'
                )
            ),
            status TEXT NOT NULL CHECK (
                status IN (
                    'pending',
                    'approved',
                    'rejected',
                    'cancelled',
                    'expired'
                )
            ),
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            decided_at TEXT,
            decision_reason TEXT,
            decision_actor TEXT
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS approval_audit_events (
            event_id TEXT PRIMARY KEY,
            approval_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK (
                event_type IN (
                    'created',
                    'approved',
                    'rejected',
                    'cancelled',
                    'expired'
                )
            ),
            actor TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            details_json TEXT NOT NULL,
            FOREIGN KEY (approval_id)
                REFERENCES approval_requests(request_id)
        )
        """
    )

    # Audit history is append-only.
    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS prevent_approval_audit_update
        BEFORE UPDATE ON approval_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'Approval audit events are immutable');
        END
        """
    )

    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS prevent_approval_audit_delete
        BEFORE DELETE ON approval_audit_events
        BEGIN
            SELECT RAISE(ABORT, 'Approval audit events are immutable');
        END
        """
    )

    connection.commit()
    return connection


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None

    return dict(row)


def _insert_audit_event(
    connection: sqlite3.Connection,
    approval_id: str,
    event_type: str,
    actor: str,
    occurred_at: str,
    details: dict[str, Any] | None = None,
) -> None:
    connection.execute(
        """
        INSERT INTO approval_audit_events (
            event_id,
            approval_id,
            event_type,
            actor,
            occurred_at,
            details_json
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()),
            approval_id,
            event_type,
            actor,
            occurred_at,
            json.dumps(
                details or {},
                sort_keys=True,
                separators=(",", ":"),
            ),
        ),
    )


def create_approval_request(
    *,
    request_id: str,
    action_type: str,
    payload_json: str,
    payload_hash: str,
    source: str,
    sensitivity: str,
    created_at: str,
    expires_at: str,
) -> dict[str, Any]:
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            """
            INSERT INTO approval_requests (
                request_id,
                action_type,
                payload_json,
                payload_hash,
                source,
                sensitivity,
                status,
                created_at,
                expires_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (
                request_id,
                action_type,
                payload_json,
                payload_hash,
                source,
                sensitivity,
                created_at,
                expires_at,
            ),
        )

        _insert_audit_event(
            connection,
            request_id,
            "created",
            "system",
            created_at,
            {"payload_hash": payload_hash},
        )

        row = connection.execute(
            """
            SELECT *
            FROM approval_requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        connection.commit()
        return _row_to_dict(row)

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_approval_request(request_id: str) -> dict[str, Any] | None:
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM approval_requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        return _row_to_dict(row)
    finally:
        connection.close()


def list_approval_requests(
    *,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    connection = get_connection()

    try:
        if status is None:
            total_row = connection.execute(
                "SELECT COUNT(*) AS total FROM approval_requests"
            ).fetchone()

            rows = connection.execute(
                """
                SELECT *
                FROM approval_requests
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        else:
            total_row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM approval_requests
                WHERE status = ?
                """,
                (status,),
            ).fetchone()

            rows = connection.execute(
                """
                SELECT *
                FROM approval_requests
                WHERE status = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (status, limit, offset),
            ).fetchall()

        return [dict(row) for row in rows], total_row["total"]
    finally:
        connection.close()


def _expire_request(
    connection: sqlite3.Connection,
    request_id: str,
    now: str,
) -> None:
    connection.execute(
        """
        UPDATE approval_requests
        SET status = 'expired',
            decided_at = ?,
            decision_actor = 'system',
            decision_reason = 'Approval request expired.'
        WHERE request_id = ?
          AND status = 'pending'
        """,
        (now, request_id),
    )

    _insert_audit_event(
        connection,
        request_id,
        "expired",
        "system",
        now,
    )


def expire_pending_requests(now: str) -> int:
    """Expire overdue pending requests and audit each transition atomically."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        rows = connection.execute(
            """
            SELECT request_id
            FROM approval_requests
            WHERE status = 'pending'
              AND expires_at <= ?
            """,
            (now,),
        ).fetchall()

        for row in rows:
            _expire_request(connection, row["request_id"], now)

        connection.commit()
        return len(rows)

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def decide_approval_request(
    *,
    request_id: str,
    decision: str,
    expected_payload_hash: str,
    reason: str | None,
    now: str,
) -> dict[str, Any]:
    """Atomically approve or reject one pending request."""

    if decision not in {"approved", "rejected"}:
        raise ValueError("Unsupported approval decision.")

    connection = get_connection()
    error: Exception | None = None
    result: dict[str, Any] | None = None

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT *
            FROM approval_requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if row is None:
            error = ApprovalNotFoundError(request_id)

        elif row["status"] != "pending":
            error = ApprovalStateConflictError(
                f"Request is already {row['status']}."
            )

        else:
            actual_hash = calculate_payload_hash(row["payload_json"])

            if (
                actual_hash != row["payload_hash"]
                or actual_hash != expected_payload_hash
            ):
                error = ApprovalIntegrityError(
                    "Payload integrity verification failed."
                )

            elif row["expires_at"] <= now:
                _expire_request(connection, request_id, now)
                error = ApprovalExpiredError(
                    "Approval request has expired."
                )

            else:
                cursor = connection.execute(
                    """
                    UPDATE approval_requests
                    SET status = ?,
                        decided_at = ?,
                        decision_reason = ?,
                        decision_actor = 'owner'
                    WHERE request_id = ?
                      AND status = 'pending'
                      AND expires_at > ?
                    """,
                    (
                        decision,
                        now,
                        reason,
                        request_id,
                        now,
                    ),
                )

                if cursor.rowcount != 1:
                    error = ApprovalStateConflictError(
                        "Approval request could not be transitioned."
                    )
                else:
                    _insert_audit_event(
                        connection,
                        request_id,
                        decision,
                        "owner",
                        now,
                        {
                            "payload_hash": actual_hash,
                            "reason": reason,
                        },
                    )

                    updated_row = connection.execute(
                        """
                        SELECT *
                        FROM approval_requests
                        WHERE request_id = ?
                        """,
                        (request_id,),
                    ).fetchone()

                    result = _row_to_dict(updated_row)

        connection.commit()

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    if error is not None:
        raise error

    if result is None:
        raise ApprovalStateConflictError(
            "Approval request could not be transitioned."
        )

    return result


def cancel_approval_request(
    *,
    request_id: str,
    reason: str | None,
    now: str,
) -> dict[str, Any]:
    """Cancel a pending request. Cancellation never authorizes execution."""

    connection = get_connection()
    error: Exception | None = None
    result: dict[str, Any] | None = None

    try:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT *
            FROM approval_requests
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if row is None:
            error = ApprovalNotFoundError(request_id)

        elif row["status"] != "pending":
            error = ApprovalStateConflictError(
                f"Request is already {row['status']}."
            )

        elif row["expires_at"] <= now:
            _expire_request(connection, request_id, now)
            error = ApprovalExpiredError(
                "Approval request has expired."
            )

        else:
            cursor = connection.execute(
                """
                UPDATE approval_requests
                SET status = 'cancelled',
                    decided_at = ?,
                    decision_reason = ?,
                    decision_actor = 'owner'
                WHERE request_id = ?
                  AND status = 'pending'
                  AND expires_at > ?
                """,
                (now, reason, request_id, now),
            )

            if cursor.rowcount != 1:
                error = ApprovalStateConflictError(
                    "Approval request could not be cancelled."
                )
            else:
                _insert_audit_event(
                    connection,
                    request_id,
                    "cancelled",
                    "owner",
                    now,
                    {"reason": reason},
                )

                updated_row = connection.execute(
                    """
                    SELECT *
                    FROM approval_requests
                    WHERE request_id = ?
                    """,
                    (request_id,),
                ).fetchone()

                result = _row_to_dict(updated_row)

        connection.commit()

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    if error is not None:
        raise error

    if result is None:
        raise ApprovalStateConflictError(
            "Approval request could not be cancelled."
        )

    return result


def get_approval_audit_events(
    request_id: str,
) -> list[dict[str, Any]]:
    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM approval_audit_events
            WHERE approval_id = ?
            ORDER BY occurred_at ASC, event_id ASC
            """,
            (request_id,),
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        connection.close()