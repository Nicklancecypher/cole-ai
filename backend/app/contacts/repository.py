
import sqlite3
import uuid
from datetime import datetime, timezone

from app.core.config import settings


def get_connection() -> sqlite3.Connection:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(settings.database_path))
    connection.row_factory = sqlite3.Row

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS contacts (
            contact_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            phone_number TEXT NOT NULL UNIQUE,
            relationship TEXT NOT NULL,
            owner_verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    connection.commit()

    return connection


def create_contact(display_name: str, phone_number: str) -> dict:
    contact_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO contacts (
                contact_id,
                display_name,
                phone_number,
                relationship,
                owner_verified,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                contact_id,
                display_name,
                phone_number,
                "new_contact",
                0,
                created_at,
            ),
        )
        connection.commit()

        row = connection.execute(
            "SELECT * FROM contacts WHERE contact_id = ?",
            (contact_id,),
        ).fetchone()

        return dict(row)
    finally:
        connection.close()


def get_contact(contact_id: str) -> dict | None:
    connection = get_connection()

    try:
        row = connection.execute(
            "SELECT * FROM contacts WHERE contact_id = ?",
            (contact_id,),
        ).fetchone()

        return dict(row) if row else None
    finally:
        connection.close()

def get_contact_by_phone_number(phone_number: str) -> dict | None:
    normalized_number = "".join(
        character for character in phone_number
        if character.isdigit()
    )

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT * FROM contacts
            WHERE REPLACE(phone_number, '+', '') = ?
            """,
            (normalized_number,),
        ).fetchone()

        return dict(row) if row else None
    finally:
        connection.close()


def list_contacts() -> list[dict]:
    connection = get_connection()

    try:
        rows = connection.execute(
            "SELECT * FROM contacts ORDER BY created_at DESC"
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        connection.close()


def classify_contact(
    contact_id: str,
    relationship: str,
) -> dict | None:
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE contacts
            SET relationship = ?, owner_verified = 1
            WHERE contact_id = ?
            """,
            (relationship, contact_id),
        )
        connection.commit()

        if cursor.rowcount == 0:
            return None

        row = connection.execute(
            "SELECT * FROM contacts WHERE contact_id = ?",
            (contact_id,),
        ).fetchone()

        return dict(row)
    finally:
        connection.close()
