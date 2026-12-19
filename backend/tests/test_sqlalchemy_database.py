import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
import app.core.database as database

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core import database
from app.core.database import (
    SQLITE_BUSY_TIMEOUT_MS,
    create_configured_database_engine,
    create_database_engine,
    database_connection,
    database_transaction,
    dispose_database_engine,
    get_configured_database_url,
    get_database_engine,
    is_unique_constraint_violation,
    normalize_database_url,
)


@pytest.fixture(autouse=True)
def reset_shared_engine():
    dispose_database_engine()
    yield
    dispose_database_engine()

@pytest.fixture
def isolated_shared_database(monkeypatch, tmp_path):
    """Keep shared-engine tests isolated from the application database."""

    database.dispose_database_engine()

    test_database = tmp_path / "shared_engine_test.db"

    monkeypatch.setattr(
        database,
        "get_configured_database_url",
        lambda: (
            f"sqlite+pysqlite:///{test_database.as_posix()}"
        ),
    )

    yield

    database.dispose_database_engine()


def test_normalize_postgres_url_uses_psycopg():
    assert normalize_database_url(
        "postgres://user:password@localhost/cole_ai"
    ) == "postgresql+psycopg://user:password@localhost/cole_ai"


def test_normalize_postgresql_url_uses_psycopg():
    assert normalize_database_url(
        "postgresql://user:password@localhost/cole_ai"
    ) == "postgresql+psycopg://user:password@localhost/cole_ai"


def test_normalize_database_url_preserves_explicit_driver():
    url = "postgresql+psycopg://user:password@localhost/cole_ai"

    assert normalize_database_url(url) == url


def test_normalize_database_url_rejects_empty_value():
    with pytest.raises(ValueError):
        normalize_database_url("   ")


def test_sqlalchemy_sqlite_engine_executes_query():
    engine = create_database_engine("sqlite+pysqlite:///:memory:")

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1")
            ).scalar_one()

        assert result == 1
    finally:
        engine.dispose()


def test_sqlalchemy_sqlite_engine_enables_foreign_keys():
    engine = create_database_engine("sqlite+pysqlite:///:memory:")

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("PRAGMA foreign_keys")
            ).scalar_one()

        assert result == 1
    finally:
        engine.dispose()


def test_sqlalchemy_sqlite_engine_sets_busy_timeout():
    engine = create_database_engine("sqlite+pysqlite:///:memory:")

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("PRAGMA busy_timeout")
            ).scalar_one()

        assert result == SQLITE_BUSY_TIMEOUT_MS
    finally:
        engine.dispose()


def test_postgresql_url_selects_psycopg_driver():
    url = normalize_database_url(
        "postgresql://user:password@localhost/cole_ai"
    )

    assert make_url(url).drivername == "postgresql+psycopg"


def test_configured_database_defaults_to_sqlite(monkeypatch, tmp_path):
    database_path = tmp_path / "local" / "cole_ai.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    parsed_url = make_url(get_configured_database_url())

    assert parsed_url.drivername == "sqlite+pysqlite"
    assert parsed_url.database == str(database_path)


def test_configured_database_uses_custom_sqlite_path(
    monkeypatch,
    tmp_path,
):
    database_path = tmp_path / "custom" / "cole_ai.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    parsed_url = make_url(get_configured_database_url())

    assert parsed_url.database == str(database_path)


def test_configured_database_normalizes_postgresql_url(monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_url",
        SecretStr("postgresql://user:password@localhost/cole_ai"),
    )

    parsed_url = make_url(get_configured_database_url())

    assert parsed_url.drivername == "postgresql+psycopg"


def test_configured_database_normalizes_legacy_postgres_url(monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_url",
        SecretStr("postgres://user:password@localhost/cole_ai"),
    )

    parsed_url = make_url(get_configured_database_url())

    assert parsed_url.drivername == "postgresql+psycopg"


def test_configured_database_reads_current_settings(
    monkeypatch,
    tmp_path,
):
    first_path = tmp_path / "first.db"
    second_path = tmp_path / "second.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", first_path)

    first_url = get_configured_database_url()

    monkeypatch.setattr(settings, "database_path", second_path)

    second_url = get_configured_database_url()

    assert make_url(first_url).database == str(first_path)
    assert make_url(second_url).database == str(second_path)


def test_configured_engine_does_not_create_database_file(
    monkeypatch,
    tmp_path,
):
    database_path = tmp_path / "not_created.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    engine = create_configured_database_engine()

    try:
        assert engine.dialect.name == "sqlite"
        assert not database_path.exists()
    finally:
        engine.dispose()


def test_configured_engine_uses_current_settings(
    monkeypatch,
    tmp_path,
):
    database_path = tmp_path / "configured.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    engine = create_configured_database_engine()

    try:
        assert engine.url.database == str(database_path)
        assert not database_path.exists()
    finally:
        engine.dispose()


# Shared engine lifecycle tests


def test_shared_engine_is_reused():
    first_engine = get_database_engine()
    second_engine = get_database_engine()

    assert first_engine is second_engine


def test_shared_engine_is_initialized_only_once(monkeypatch):
    calls = []

    original_factory = database.create_configured_database_engine

    def tracked_factory(**options):
        calls.append(True)
        return original_factory(**options)

    monkeypatch.setattr(
        database,
        "create_configured_database_engine",
        tracked_factory,
    )

    first_engine = get_database_engine()
    second_engine = get_database_engine()

    assert first_engine is second_engine
    assert len(calls) == 1


def test_shared_engine_is_safe_under_concurrent_access():
    with ThreadPoolExecutor(max_workers=8) as executor:
        engines = list(
            executor.map(
                lambda _: get_database_engine(),
                range(16),
            )
        )

    assert all(engine is engines[0] for engine in engines)


def test_dispose_shared_engine_resets_lifecycle():
    first_engine = get_database_engine()

    dispose_database_engine()

    second_engine = get_database_engine()

    assert second_engine is not first_engine


def test_dispose_shared_engine_is_safe_when_uninitialized():
    dispose_database_engine()

    assert get_database_engine() is not None


# Managed connection tests


def test_database_connection_executes_query():
    with database_connection() as connection:
        result = connection.execute(
            text("SELECT 1")
        ).scalar_one()

    assert result == 1


def test_database_connection_closes_after_context():
    with database_connection() as connection:
        assert connection.closed is False

    assert connection.closed is True


def test_database_connection_remains_usable_after_exception():
    with pytest.raises(RuntimeError):
        with database_connection() as connection:
            connection.execute(text("SELECT 1"))
            raise RuntimeError("Expected test failure")

    with database_connection() as connection:
        assert connection.execute(
            text("SELECT 2")
        ).scalar_one() == 2


# Managed transaction tests


def test_database_transaction_commits_successful_operation(
    isolated_shared_database,
):
    with database_transaction() as connection:
        connection.execute(
            text(
                "CREATE TABLE transaction_commit_test "
                "(value INTEGER)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO transaction_commit_test (value) "
                "VALUES (42)"
            )
        )

    with database_connection() as connection:
        result = connection.execute(
            text(
                "SELECT value FROM transaction_commit_test"
            )
        ).scalar_one()

    assert result == 42

def test_database_transaction_rolls_back_on_exception(
    isolated_shared_database,
):
    with database_transaction() as connection:
        connection.execute(
            text(
                "CREATE TABLE transaction_rollback_test "
                "(value INTEGER)"
            )
        )

    with pytest.raises(RuntimeError):
        with database_transaction() as connection:
            connection.execute(
                text(
                    "INSERT INTO transaction_rollback_test (value) "
                    "VALUES (99)"
                )
            )
            raise RuntimeError("Force transaction rollback")

    with database_connection() as connection:
        result = connection.execute(
            text(
                "SELECT COUNT(*) FROM transaction_rollback_test"
            )
        ).scalar_one()

    assert result == 0

def test_database_transaction_closes_connection_after_commit():
    with database_transaction() as connection:
        connection.execute(text("SELECT 1"))

    assert connection.closed is True


def test_database_transaction_closes_connection_after_rollback():
    connection = None

    with pytest.raises(RuntimeError):
        with database_transaction() as active_connection:
            connection = active_connection
            raise RuntimeError("Force rollback")

    assert connection is not None
    assert connection.closed is True


# Cross-database constraint tests


def test_detects_sqlite_unique_constraint_violation(tmp_path):
    engine = create_database_engine(
        f"sqlite+pysqlite:///{tmp_path / 'unique_test.db'}"
    )

    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE unique_test "
                    "(id INTEGER PRIMARY KEY, name TEXT UNIQUE)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO unique_test (id, name) "
                    "VALUES (1, 'cole')"
                )
            )

        with pytest.raises(IntegrityError) as captured:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO unique_test (id, name) "
                        "VALUES (2, 'cole')"
                    )
                )

        assert is_unique_constraint_violation(captured.value)
    finally:
        engine.dispose()


def test_detects_sqlite_primary_key_violation(tmp_path):
    engine = create_database_engine(
        f"sqlite+pysqlite:///{tmp_path / 'primary_key_test.db'}"
    )

    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE TABLE primary_key_test "
                    "(id INTEGER PRIMARY KEY)"
                )
            )
            connection.execute(
                text("INSERT INTO primary_key_test (id) VALUES (1)")
            )

        with pytest.raises(IntegrityError) as captured:
            with engine.begin() as connection:
                connection.execute(
                    text("INSERT INTO primary_key_test (id) VALUES (1)")
                )

        assert is_unique_constraint_violation(captured.value)
    finally:
        engine.dispose()


def test_detects_postgresql_unique_violation():
    class FakePostgresError(Exception):
        sqlstate = "23505"

    wrapped_error = IntegrityError(
        "INSERT",
        {},
        FakePostgresError("duplicate key"),
    )

    assert is_unique_constraint_violation(wrapped_error)


def test_does_not_classify_foreign_key_violation_as_unique():
    class FakePostgresError(Exception):
        sqlstate = "23503"

    wrapped_error = IntegrityError(
        "INSERT",
        {},
        FakePostgresError("foreign key violation"),
    )

    assert not is_unique_constraint_violation(wrapped_error)


def test_does_not_classify_non_integrity_error_as_unique():
    assert not is_unique_constraint_violation(
        ValueError("Not an integrity error")
    )


def test_does_not_classify_unrelated_sqlite_integrity_error_as_unique():
    wrapped_error = IntegrityError(
        "INSERT",
        {},
        sqlite3.IntegrityError("NOT NULL constraint failed"),
    )

    assert not is_unique_constraint_violation(wrapped_error)