from datetime import datetime

from app.database.db import get_connection, insert_email
from app.routers import data


def _user_with_email():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (email_address, last_sync_time) VALUES ('t@example.com', '2025-12-15 09:00:00') RETURNING id"
    )
    user_id = cursor.fetchone()[0]
    insert_email(cursor, user_id, {
        "gmail_message_id": "m1", "thread_id": "t1", "sender": "a@b.c", "subject": "s",
        "body": "b", "snippet": "", "received_at": "2025-12-15 23:30:00",
        "has_attachment": False, "labels": "[]",
    })
    conn.commit()
    conn.close()
    return user_id


class _FakeRequest:
    session = {}


def test_email_timestamps_are_marked_utc(client):
    # Naive ISO strings are parsed as local time by browsers, which moves
    # 23:30 UTC to the next or previous day depending on the user's zone.
    from tests.conftest import log_in

    log_in(client, _user_with_email())
    [email] = client.get("/emails").json()
    assert email["received_at"] == "2025-12-15T23:30:00Z"


def test_me_timestamps_are_marked_utc(db):
    user_id = _user_with_email()
    me = data.get_me(_FakeRequest(), user_id=user_id)
    assert me["last_sync_time"] == "2025-12-15T09:00:00Z"
    assert me["created_at"].endswith("Z")
    datetime.fromisoformat(me["created_at"].replace("Z", "+00:00"))


def test_tasks_and_meetings_link_to_their_source_email(client):
    from tests.conftest import log_in

    user_id = _user_with_email()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO tasks (title, source_email_id) VALUES ('t', 1)")
    cursor.execute("INSERT INTO meetings (title, meeting_date, source_email_id) VALUES ('m', '2026-12-20', 1)")
    conn.commit()
    conn.close()
    log_in(client, user_id)

    source = {"id": 1, "subject": "s", "sender": "a@b.c", "thread_id": "t1"}
    assert client.get("/tasks").json()[0]["source_email"] == source
    assert client.get("/meetings").json()[0]["source_email"] == source


def test_emails_include_id_and_thread_id(client):
    from tests.conftest import log_in

    log_in(client, _user_with_email())
    email = client.get("/emails").json()[0]
    assert (email["id"], email["thread_id"]) == (1, "t1")
