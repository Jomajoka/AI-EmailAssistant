import os
import time
from datetime import datetime, timezone

import pytest

from app.database.db import get_connection
from app.routers import sync
from app.services import sync_service
from tests.fake_gmail import FakeGmailService, message, text_part

BASE = 1765789200  # 2025-12-15 09:00:00 UTC


def _messages(n):
    # One message a minute; msg-0 is the oldest.
    return [
        message(f"msg-{i}", text_part("text/plain", f"body {i}"), internal_date=str((BASE + 60 * i) * 1000))
        for i in range(n)
    ]


def _query(sql, params=()):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


@pytest.fixture
def user_id(db):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (email_address) VALUES ('test@example.com') RETURNING id")
    uid = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return uid


@pytest.fixture
def gmail(monkeypatch):
    holder = {}
    monkeypatch.setattr(sync_service, "get_gmail_service", lambda user_id: holder["service"])

    def use(messages, page_size=100):
        holder["service"] = FakeGmailService(messages, page_size=page_size)
        return holder["service"]

    return use


def _stored_ids():
    return {r[0] for r in _query("SELECT gmail_message_id FROM emails")}


def test_follows_next_page_token(user_id, gmail):
    service = gmail(_messages(45), page_size=20)

    result = sync.sync_emails(user_id=user_id, _csrf=None)

    assert _stored_ids() == {f"msg-{i}" for i in range(45)}
    assert result["new_emails_fetched"] == 45
    assert result["more_available"] is False
    assert len(service.list_calls) == 3


def test_cap_fetches_oldest_first_and_next_sync_resumes(user_id, gmail, monkeypatch):
    monkeypatch.setattr(sync_service, "SYNC_MAX_MESSAGES", 10)
    gmail(_messages(25), page_size=7)

    first = sync.sync_emails(user_id=user_id, _csrf=None)
    assert first["more_available"] is True
    assert _stored_ids() == {f"msg-{i}" for i in range(10)}
    # last_sync_time is the newest stored email, not "now", so nothing is skipped.
    assert _query("SELECT last_sync_time FROM users") == [(datetime(2025, 12, 15, 9, 9),)]

    second = sync.sync_emails(user_id=user_id, _csrf=None)
    assert second["more_available"] is True
    assert _stored_ids() == {f"msg-{i}" for i in range(20)}

    third = sync.sync_emails(user_id=user_id, _csrf=None)
    assert third["more_available"] is False
    assert _stored_ids() == {f"msg-{i}" for i in range(25)}


def test_already_stored_messages_are_not_fetched_again(user_id, gmail):
    gmail(_messages(5))
    sync.sync_emails(user_id=user_id, _csrf=None)

    # Forget the sync time so the next sync lists all 5 again.
    conn = get_connection()
    conn.cursor().execute("UPDATE users SET last_sync_time = NULL")
    conn.commit()
    conn.close()
    service = gmail(_messages(5))
    result = sync.sync_emails(user_id=user_id, _csrf=None)

    assert result["new_emails_fetched"] == 0
    assert service.get_calls == []


@pytest.fixture
def non_utc_local_time():
    """Run with a local zone east of UTC. On Windows (no tzset) the system zone applies."""
    previous = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Kolkata"
    if hasattr(time, "tzset"):
        time.tzset()
    yield
    if previous is None:
        del os.environ["TZ"]
    else:
        os.environ["TZ"] = previous
    if hasattr(time, "tzset"):
        time.tzset()


def test_last_sync_time_is_read_as_utc(user_id, gmail, non_utc_local_time):
    # TIMESTAMP columns come back naive; they hold UTC and must not be read as local time.
    conn = get_connection()
    conn.cursor().execute("UPDATE users SET last_sync_time = '2025-12-15 09:00:00'")
    conn.commit()
    conn.close()
    service = gmail([])

    sync.sync_emails(user_id=user_id, _csrf=None)

    expected = int(datetime(2025, 12, 15, 9, 0, tzinfo=timezone.utc).timestamp()) - 60
    assert service.list_calls[0]["q"].endswith(f"after:{expected}")
