from sqlalchemy import text

from app.core.database import (
    SQLITE_BUSY_TIMEOUT_MS,
    create_database_engine,
    normalize_database_url,
)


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
    try:
        normalize_database_url("   ")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected empty database URL to fail.")


def test_sqlalchemy_sqlite_engine_executes_query():
    engine = create_database_engine("sqlite+pysqlite:///:memory:")

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()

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
    from sqlalchemy.engine import make_url

    url = normalize_database_url(
        "postgresql://user:password@localhost/cole_ai"
    )

    assert make_url(url).drivername == "postgresql+psycopg"
