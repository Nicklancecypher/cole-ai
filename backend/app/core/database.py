import sqlite3
from pathlib import Path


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
