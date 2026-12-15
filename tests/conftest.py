import os
from urllib.parse import urlparse

import pytest
from cryptography.fernet import Fernet

# Must be set before any app module is imported: encryption reads it lazily,
# but app.api validates it at startup.
os.environ.setdefault("EMAIL_ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-at-least-32-characters")
os.environ.setdefault("OPENROUTER_API_KEY", "test-openrouter-key")
os.environ.setdefault("LLM_MODEL", "test/model")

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
            "TRUNCATE users, emails, tasks, meetings, jobs RESTART IDENTITY CASCADE"
        )
        conn.commit()
    finally:
        conn.close()


@pytest.fixture
def client(db):
    """A TestClient for the full app, on the test database."""
    from fastapi.testclient import TestClient

    from app.api import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


def make_user(email="user@example.com", **columns):
    from app.database.db import get_connection

    names = ["email_address", *columns]
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"INSERT INTO users ({', '.join(names)}) VALUES ({', '.join(['%s'] * len(names))}) RETURNING id",
            (email, *columns.values()),
        )
        user_id = cursor.fetchone()[0]
        conn.commit()
        return user_id
    finally:
        conn.close()


CSRF = "test-csrf-token"


def session_cookie(data):
    """A cookie value Starlette's SessionMiddleware accepts for this session dict."""
    import json
    from base64 import b64encode

    from itsdangerous import TimestampSigner

    signer = TimestampSigner(os.environ["SECRET_KEY"])
    return signer.sign(b64encode(json.dumps(data).encode("utf-8"))).decode("utf-8")


def log_in(client, user_id, **extra):
    """Give client a signed-in session; unsafe requests need headers={"X-CSRF-Token": CSRF}."""
    # Drop cookies the server set earlier; otherwise two "session" cookies coexist.
    client.cookies.clear()
    client.cookies.set("session", session_cookie({"user_id": user_id, "csrf_token": CSRF, **extra}))
