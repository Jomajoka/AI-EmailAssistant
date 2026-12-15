import pytest
import requests

from app.auth import google
from app.database.db import get_connection, insert_email
from app.security.encryption import encrypt_value
from tests.conftest import CSRF, log_in, make_user


def _count(sql, params=()):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql, params)
    value = cursor.fetchone()[0]
    conn.close()
    return value


def _user_with_data(email):
    user_id = make_user(email, refresh_token=encrypt_value(f"refresh-{email}"), access_token=encrypt_value("a"))
    conn = get_connection()
    cursor = conn.cursor()
    insert_email(cursor, user_id, {
        "gmail_message_id": f"m-{email}", "thread_id": "t", "sender": "s", "subject": "s",
        "body": "b", "snippet": "", "received_at": "2026-12-15 09:00:00",
        "has_attachment": False, "labels": "[]",
    })
    cursor.execute("SELECT id FROM emails WHERE user_id = %s", (user_id,))
    email_id = cursor.fetchone()[0]
    cursor.execute("INSERT INTO tasks (title, source_email_id) VALUES ('t', %s)", (email_id,))
    cursor.execute("INSERT INTO meetings (title, meeting_date, source_email_id) VALUES ('m', '2026-12-20', %s)", (email_id,))
    conn.commit()
    conn.close()
    return user_id


@pytest.fixture
def revoke_calls(monkeypatch):
    calls = []

    class Response:
        status_code = 200

    def post(url, data=None, timeout=None, **kwargs):
        calls.append({"url": url, "data": data, "timeout": timeout})
        return Response()

    monkeypatch.setattr(google.requests, "post", post)
    return calls


def test_delete_removes_only_this_users_data(client, revoke_calls):
    keep = _user_with_data("keep@example.com")
    gone = _user_with_data("gone@example.com")
    log_in(client, gone)

    r = client.delete("/me", headers={"X-CSRF-Token": CSRF})

    assert r.status_code == 200
    assert _count("SELECT count(*) FROM users WHERE id = %s", (gone,)) == 0
    assert _count("SELECT count(*) FROM emails WHERE user_id = %s", (gone,)) == 0
    assert _count("SELECT count(*) FROM users WHERE id = %s", (keep,)) == 1
    assert _count("SELECT count(*) FROM emails") == 1
    assert _count("SELECT count(*) FROM tasks") == 1
    assert _count("SELECT count(*) FROM meetings") == 1


def test_delete_revokes_the_google_token(client, revoke_calls):
    log_in(client, _user_with_data("gone@example.com"))

    client.delete("/me", headers={"X-CSRF-Token": CSRF})

    assert revoke_calls == [{
        "url": "https://oauth2.googleapis.com/revoke",
        "data": {"token": "refresh-gone@example.com"},
        "timeout": 10,
    }]


def test_delete_still_happens_when_revoke_fails(client, monkeypatch):
    def post(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(google.requests, "post", post)
    user_id = _user_with_data("gone@example.com")
    log_in(client, user_id)

    r = client.delete("/me", headers={"X-CSRF-Token": CSRF})

    assert r.status_code == 200
    assert r.json()["google_access_revoked"] is False
    assert _count("SELECT count(*) FROM users") == 0


def test_session_ends_after_delete(client, revoke_calls):
    log_in(client, _user_with_data("gone@example.com"))
    client.delete("/me", headers={"X-CSRF-Token": CSRF})
    assert client.get("/me").status_code == 401


def test_delete_requires_csrf_token(client, revoke_calls):
    log_in(client, _user_with_data("gone@example.com"))
    assert client.delete("/me").status_code == 403
    assert _count("SELECT count(*) FROM users") == 1
