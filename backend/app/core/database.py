import sqlite3
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine


SQLITE_TIMEOUT_SECONDS = 10
SQLITE_BUSY_TIMEOUT_MS = 10_000


def get_database_connection(
    database_path: str | Path,
) -> sqlite3.Connection:
    """Open a consistently configured COLE AI SQLite connection."""

    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        path,
        timeout=SQLITE_TIMEOUT_SECONDS,
    )

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}"
        )
        return connection
    except Exception:
        connection.close()
        raise


def normalize_database_url(database_url: str) -> str:
    """Normalize PostgreSQL URLs to use the Psycopg 3 driver."""

    normalized = database_url.strip()

    if not normalized:
        raise ValueError("Database URL must not be empty.")

    if normalized.startswith("postgres://"):
        return normalized.replace(
            "postgres://",
            "postgresql+psycopg://",
            1,
        )

    if normalized.startswith("postgresql://"):
        return normalized.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    return normalized


def create_database_engine(
    database_url: str,
    **engine_options: Any,
) -> Engine:
    """
    Create a SQLAlchemy engine.

    SQLite connections retain the application's existing foreign-key
    and busy-timeout guarantees. PostgreSQL URLs use Psycopg 3.
    """

    normalized_url = normalize_database_url(database_url)

    options: dict[str, Any] = {
        "pool_pre_ping": True,
    }
    options.update(engine_options)

    if normalized_url.startswith("sqlite"):
        connect_args = dict(options.pop("connect_args", {}))
        connect_args.setdefault("timeout", SQLITE_TIMEOUT_SECONDS)
        options["connect_args"] = connect_args

        engine = create_engine(normalized_url, **options)

        @event.listens_for(engine, "connect")
        def configure_sqlite_connection(
            dbapi_connection: Any,
            connection_record: Any,
        ) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys = ON")
                cursor.execute(
                    f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}"
                )
            finally:
                cursor.close()

        return engine

    return create_engine(normalized_url, **options)
