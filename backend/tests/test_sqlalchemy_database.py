
from sqlalchemy import text
from sqlalchemy.engine import make_url
from pydantic import SecretStr

from app.core.config import settings
from app.core.database import (
    SQLITE_BUSY_TIMEOUT_MS,
    create_configured_database_engine,
    create_database_engine,
    get_configured_database_url,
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
    url = normalize_database_url(
        "postgresql://user:password@localhost/cole_ai"
    )

    assert make_url(url).drivername == "postgresql+psycopg"


def test_configured_database_defaults_to_sqlite(monkeypatch, tmp_path):
    database_path = tmp_path / "local" / "cole_ai.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    configured_url = get_configured_database_url()
    parsed_url = make_url(configured_url)

    assert parsed_url.drivername == "sqlite+pysqlite"
    assert parsed_url.database == str(database_path)


def test_configured_database_uses_custom_sqlite_path(monkeypatch, tmp_path):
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

    configured_url = get_configured_database_url()

    assert make_url(configured_url).drivername == "postgresql+psycopg"


def test_configured_database_normalizes_legacy_postgres_url(monkeypatch):
    monkeypatch.setattr(
        settings,
        "database_url",
        SecretStr("postgres://user:password@localhost/cole_ai"),
    )

    configured_url = get_configured_database_url()

    assert make_url(configured_url).drivername == "postgresql+psycopg"


def test_configured_database_reads_current_settings(monkeypatch, tmp_path):
    first_path = tmp_path / "first.db"
    second_path = tmp_path / "second.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", first_path)

    first_url = get_configured_database_url()

    monkeypatch.setattr(settings, "database_path", second_path)

    second_url = get_configured_database_url()

    assert make_url(first_url).database == str(first_path)
    assert make_url(second_url).database == str(second_path)


def test_configured_engine_does_not_create_sqlite_database_file(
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


def test_configured_engine_uses_current_settings(monkeypatch, tmp_path):
    database_path = tmp_path / "configured.db"

    monkeypatch.setattr(settings, "database_url", None)
    monkeypatch.setattr(settings, "database_path", database_path)

    engine = create_configured_database_engine()

    try:
        assert engine.url.database == str(database_path)
        assert not database_path.exists()
    finally:
        engine.dispose()
