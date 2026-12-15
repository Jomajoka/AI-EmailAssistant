import importlib.util
import pathlib

import pytest

from app.database.db import get_connection, insert_email
from app.security.encryption import is_encrypted
from app.services import processing_service
from tests.conftest import log_in, make_user

RESULT = {
    "summary": "Ana asks to move the budget review to Friday",
    "category": "Work",
    "priority": "High",
    "tasks": [{"title": "Reply to Ana", "description": "Confirm Friday"}],
    "meetings": [{"title": "Budget review", "meeting_date": "2026-12-19", "description": "With Ana"}],
}


def _rows(sql):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    conn.close()
    return rows


def _seed_email(user_id):
    conn = get_connection()
    insert_email(conn.cursor(), user_id, {
        "gmail_message_id": "m1", "thread_id": "t1", "sender": "ana@example.com",
        "subject": "Budget", "body": "Can we move it?", "snippet": "",
        "received_at": "2026-12-15 09:00:00", "has_attachment": False, "labels": "[]",
    })
    conn.commit()
    conn.close()


@pytest.fixture
def processed_user(client, monkeypatch):
    monkeypatch.setattr(processing_service, "extract_email_intelligence", lambda *a: {
        **RESULT, "tasks": [dict(t) for t in RESULT["tasks"]], "meetings": [dict(m) for m in RESULT["meetings"]],
    })
    user_id = make_user()
    _seed_email(user_id)
    processing_service.process_unprocessed_emails(user_id)
    log_in(client, user_id)
    return user_id


def test_derived_fields_are_stored_encrypted(processed_user):
    [(summary,)] = _rows("SELECT summary FROM emails")
    [(task_title, task_desc)] = _rows("SELECT title, description FROM tasks")
    [(meeting_title, meeting_desc)] = _rows("SELECT title, description FROM meetings")
    for value in (summary, task_title, task_desc, meeting_title, meeting_desc):
        assert is_encrypted(value), value


def test_api_returns_plaintext(client, processed_user):
    assert client.get("/emails").json()[0]["summary"] == RESULT["summary"]
    task = client.get("/tasks").json()[0]
    assert (task["title"], task["description"]) == ("Reply to Ana", "Confirm Friday")
    meeting = client.get("/meetings").json()[0]
    assert (meeting["title"], meeting["description"]) == ("Budget review", "With Ana")


def _load_backfill_script():
    path = pathlib.Path(__file__).parents[1] / "scripts" / "encrypt_existing_data.py"
    spec = importlib.util.spec_from_file_location("encrypt_existing_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backfill_encrypts_legacy_plaintext_and_is_idempotent(db):
    user_id = make_user()
    _seed_email(user_id)
    conn = get_connection()
    cursor = conn.cursor()
    # Rows written before this change: plain text.
    cursor.execute("UPDATE emails SET summary = 'legacy summary'")
    cursor.execute("INSERT INTO tasks (title, description, source_email_id) VALUES ('legacy task', NULL, 1)")
    cursor.execute("INSERT INTO meetings (title, meeting_date, description, source_email_id) VALUES ('legacy meeting', '2026-12-19', 'desc', 1)")
    conn.commit()
    conn.close()

    script = _load_backfill_script()
    first = script.run(dry_run=False)
    second = script.run(dry_run=False)

    assert first["emails"]["changed"] == 1
    assert first["tasks"]["changed"] == 1
    assert first["meetings"]["changed"] == 1
    assert all(stats["changed"] == 0 for stats in second.values())
    assert is_encrypted(_rows("SELECT summary FROM emails")[0][0])
    assert _rows("SELECT description FROM tasks") == [(None,)]
    assert is_encrypted(_rows("SELECT title FROM meetings")[0][0])


def test_backfill_dry_run_changes_nothing(db):
    user_id = make_user()
    _seed_email(user_id)
    conn = get_connection()
    conn.cursor().execute("UPDATE emails SET summary = 'legacy summary'")
    conn.commit()
    conn.close()

    stats = _load_backfill_script().run(dry_run=True)

    assert stats["emails"]["changed"] == 1
    assert _rows("SELECT summary FROM emails") == [("legacy summary",)]
