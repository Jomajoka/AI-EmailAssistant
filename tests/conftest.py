import os
from urllib.parse import urlparse

import pytest
from cryptography.fernet import Fernet

# Must be set before any app module is imported: encryption reads it lazily,
# but app.api validates it at startup.
os.environ.setdefault("EMAIL_ENCRYPTION_KEY", Fernet.generate_key().decode())

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


@pytest.fixture
def db(monkeypatch):
    """A clean Postgres schema for one test.

    Skipped unless TEST_DATABASE_URL is set. The database name must contain
    "test" so this can never truncate a real database by mistake.
    """
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")

    db_name = urlparse(TEST_DATABASE_URL).path.lstrip("/")
    if "test" not in db_name:
        pytest.fail(f"Refusing to use database {db_name!r}: its name must contain 'test'")

    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)

    from app.database.db import get_connection, init_db

    init_db()
    yield
    conn = get_connection()
    try:
        conn.cursor().execute(
            "TRUNCATE users, emails, tasks, meetings RESTART IDENTITY CASCADE"
        )
        conn.commit()
    finally:
        conn.close()
