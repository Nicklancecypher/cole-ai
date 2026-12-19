import uuid
from datetime import datetime, timezone

from sqlalchemy import text

from app.core.database import database_transaction


_CREATE_CONTACTS_TABLE = text(
    """
    CREATE TABLE IF NOT EXISTS contacts (
        contact_id TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        phone_number TEXT NOT NULL UNIQUE,
        relationship TEXT NOT NULL,
        owner_verified BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TEXT NOT NULL
    )
    """
)


def _ensure_table(connection) -> None:
    connection.execute(_CREATE_CONTACTS_TABLE)


def _contact_to_dict(row) -> dict | None:
    if row is None:
        return None

    contact = dict(row)
    contact["owner_verified"] = bool(contact["owner_verified"])
    return contact


def create_contact(display_name: str, phone_number: str) -> dict:
    contact_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    with database_transaction() as connection:
        _ensure_table(connection)

        connection.execute(
            text(
                """
                INSERT INTO contacts (
                    contact_id,
                    display_name,
                    phone_number,
                    relationship,
                    owner_verified,
                    created_at
                )
                VALUES (
                    :contact_id,
                    :display_name,
                    :phone_number,
                    :relationship,
                    :owner_verified,
                    :created_at
                )
                """
            ),
            {
                "contact_id": contact_id,
                "display_name": display_name,
                "phone_number": phone_number,
                "relationship": "new_contact",
                "owner_verified": False,
                "created_at": created_at,
            },
        )

        row = connection.execute(
            text(
                """
                SELECT *
                FROM contacts
                WHERE contact_id = :contact_id
                """
            ),
            {"contact_id": contact_id},
        ).mappings().first()

        return _contact_to_dict(row)


def get_contact(contact_id: str) -> dict | None:
    with database_transaction() as connection:
        _ensure_table(connection)

        row = connection.execute(
            text(
                """
                SELECT *
                FROM contacts
                WHERE contact_id = :contact_id
                """
            ),
            {"contact_id": contact_id},
        ).mappings().first()

        return _contact_to_dict(row)


def get_contact_by_phone_number(phone_number: str) -> dict | None:
    normalized_number = "".join(
        character for character in phone_number
        if character.isdigit()
    )

    with database_transaction() as connection:
        _ensure_table(connection)

        row = connection.execute(
            text(
                """
                SELECT *
                FROM contacts
                WHERE REPLACE(phone_number, '+', '') = :phone_number
                """
            ),
            {"phone_number": normalized_number},
        ).mappings().first()

        return _contact_to_dict(row)


def list_contacts() -> list[dict]:
    with database_transaction() as connection:
        _ensure_table(connection)

        rows = connection.execute(
            text(
                """
                SELECT *
                FROM contacts
                ORDER BY created_at DESC
                """
            )
        ).mappings().all()

        return [
            _contact_to_dict(row)
            for row in rows
        ]


def classify_contact(
    contact_id: str,
    relationship: str,
) -> dict | None:
    with database_transaction() as connection:
        _ensure_table(connection)

        result = connection.execute(
            text(
                """
                UPDATE contacts
                SET relationship = :relationship,
                    owner_verified = :owner_verified
                WHERE contact_id = :contact_id
                """
            ),
            {
                "relationship": relationship,
                "owner_verified": True,
                "contact_id": contact_id,
            },
        )

        if result.rowcount == 0:
            return None

        row = connection.execute(
            text(
                """
                SELECT *
                FROM contacts
                WHERE contact_id = :contact_id
                """
            ),
            {"contact_id": contact_id},
        ).mappings().first()

        return _contact_to_dict(row)
