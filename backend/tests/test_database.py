import sqlite3

from app.core.database import (
    SQLITE_BUSY_TIMEOUT_MS,
    get_database_connection,
)


def test_database_connection_creates_parent_directory(tmp_path):
    database_path = tmp_path / "nested" / "data" / "cole_ai.db"

    connection = get_database_connection(database_path)

    try:
        assert database_path.exists()
        assert isinstance(connection, sqlite3.Connection)
    finally:
        connection.close()


def test_database_connection_uses_sqlite_row_factory(tmp_path):
    connection = get_database_connection(tmp_path / "cole_ai.db")

    try:
        assert connection.row_factory is sqlite3.Row

        connection.execute(
            "CREATE TABLE sample (sample_id INTEGER PRIMARY KEY)"
        )
        connection.execute("INSERT INTO sample DEFAULT VALUES")

        row = connection.execute(
            "SELECT sample_id FROM sample"
        ).fetchone()

        assert row["sample_id"] == 1
    finally:
        connection.close()


def test_database_connection_enables_foreign_keys(tmp_path):
    connection = get_database_connection(tmp_path / "cole_ai.db")

    try:
        result = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        assert result[0] == 1
    finally:
        connection.close()


def test_database_connection_sets_busy_timeout(tmp_path):
    connection = get_database_connection(tmp_path / "cole_ai.db")

    try:
        result = connection.execute(
            "PRAGMA busy_timeout"
        ).fetchone()

        assert result[0] == SQLITE_BUSY_TIMEOUT_MS
    finally:
        connection.close()


def test_database_connection_rejects_invalid_parent_path(tmp_path):
    database_path = tmp_path / "existing_file"
    database_path.write_text("not a directory")

    try:
        get_database_connection(database_path / "cole_ai.db")
    except OSError:
        pass
    else:
        raise AssertionError("Expected invalid database path to fail.")
