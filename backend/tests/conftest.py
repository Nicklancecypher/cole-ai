import pytest

from app.core.database import dispose_database_engine


@pytest.fixture(autouse=True)
def isolate_shared_database_engine():
    """
    Ensure each test receives an engine configured for its
    current database settings.

    Dispose before execution to prevent stale database paths.
    Dispose after execution to release connections and state.
    """
    dispose_database_engine()

    yield

    dispose_database_engine()
