import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from typing import Any, Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection, Engine, URL
from sqlalchemy.exc import IntegrityError


SQLITE_TIMEOUT_SECONDS = 10
SQLITE_BUSY_TIMEOUT_MS = 10_000

_engine: Engine | None = None
_engine_lock = RLock()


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


def get_configured_database_url() -> str:
    """Resolve the current application database URL."""

    from app.core.config import settings

    if settings.database_url is not None:
        return normalize_database_url(
            settings.database_url.get_secret_value()
        )

    sqlite_url = URL.create(
        drivername="sqlite+pysqlite",
        database=str(settings.database_path),
    )

    return sqlite_url.render_as_string(hide_password=False)


def create_database_engine(
    database_url: str,
    **engine_options: Any,
) -> Engine:
    """Create a SQLAlchemy engine with COLE AI database defaults."""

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


def create_configured_database_engine(
    **engine_options: Any,
) -> Engine:
    """Create an engine using current application settings."""

    return create_database_engine(
        get_configured_database_url(),
        **engine_options,
    )


def get_database_engine() -> Engine:
    """
    Return the shared application engine.

    The engine is initialized lazily and reused across operations.
    """

    global _engine

    with _engine_lock:
        if _engine is None:
            _engine = create_configured_database_engine()

        return _engine


def dispose_database_engine() -> None:
    """Dispose of the shared engine and reset its lifecycle."""

    global _engine

    with _engine_lock:
        if _engine is not None:
            _engine.dispose()
            _engine = None


@contextmanager
def database_connection() -> Iterator[Connection]:
    """Provide a managed database connection."""

    engine = get_database_engine()

    with engine.connect() as connection:
        yield connection


@contextmanager
def database_transaction() -> Iterator[Connection]:
    """
    Provide a managed transaction.

    Successful operations commit automatically.
    Exceptions trigger rollback automatically.
    """

    engine = get_database_engine()

    with engine.begin() as connection:
        yield connection


def is_unique_constraint_violation(error: BaseException) -> bool:
    """
    Identify unique constraint violations across supported drivers.

    Supports SQLite and PostgreSQL through SQLAlchemy IntegrityError.
    """

    if not isinstance(error, IntegrityError):
        return False

    original_error = error.orig

    sqlite_error_name = getattr(
        original_error,
        "sqlite_errorname",
        None,
    )

    if sqlite_error_name in {
        "SQLITE_CONSTRAINT_UNIQUE",
        "SQLITE_CONSTRAINT_PRIMARYKEY",
    }:
        return True

    sqlstate = (
        getattr(original_error, "sqlstate", None)
        or getattr(original_error, "pgcode", None)
    )

    if sqlstate == "23505":
        return True

    return False