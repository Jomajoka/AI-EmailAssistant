import pytest

from app.database.db import get_connection, insert_email
from app.services import processing_service


def _result(summary, tasks=(), meetings=()):
    return {
        "summary": summary,
        "category": "Work",
        "priority": "Medium",
        "tasks": [dict(t) for t in tasks],
        "meetings": [dict(m) for m in meetings],
    }


def _seed(subjects):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (email_address) VALUES ('test@example.com') RETURNING id"
    )
    user_id = cursor.fetchone()[0]
    for i, subject in enumerate(subjects):
        insert_email(cursor, user_id, {
            "gmail_message_id": f"msg-{i}",
            "thread_id": f"thread-{i}",
            "sender": "sender@example.com",
            "subject": subject,
            "body": f"body of {subject}",
            "snippet": "",
            "received_at": f"2026-12-0{i + 1} 09:00:00",
            "has_attachment": False,
            "labels": "[]",
        })
    conn.commit()
    conn.close()
    return user_id


def _rows(sql):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql)
    rows = cursor.fetchall()
    conn.close()
    return rows


@pytest.fixture
def fake_llm(monkeypatch):
    results = {}

    def extract(subject, body, received_at, sender):
        outcome = results[subject]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(processing_service, "extract_email_intelligence", extract)
    return results


def test_invalid_meeting_does_not_roll_back_other_emails(db, fake_llm):
    user_id = _seed(["one", "two", "three"])
    fake_llm["one"] = _result("s1", tasks=[{"title": "Task one"}])
    fake_llm["two"] = _result(
        "s2",
        tasks=[{"title": "Task two"}],
        meetings=[{"title": "Sync", "meeting_date": None}],
    )
    fake_llm["three"] = _result(
        "s3", meetings=[{"title": "Review", "meeting_date": "2026-12-20"}]
    )

    processing_service.process_unprocessed_emails(user_id)

    assert _rows("SELECT summary, processed FROM emails ORDER BY id") == [
        ("s1", True),
        ("s2", True),
        ("s3", True),
    ]
    assert _rows("SELECT title FROM tasks ORDER BY id") == [("Task one",), ("Task two",)]
    # The meeting with no date is dropped; the valid one is kept.
    assert _rows("SELECT title, meeting_date FROM meetings") == [("Review", "2026-12-20")]


def test_task_without_title_is_dropped(db, fake_llm):
    user_id = _seed(["one"])
    fake_llm["one"] = _result(
        "s1", tasks=[{"description": "no title"}, {"title": "Real task"}]
    )

    processing_service.process_unprocessed_emails(user_id)

    assert _rows("SELECT title FROM tasks") == [("Real task",)]
    assert _rows("SELECT processed FROM emails") == [(True,)]


def test_llm_failure_leaves_email_unprocessed_and_others_saved(db, fake_llm):
    user_id = _seed(["one", "two"])
    fake_llm["one"] = RuntimeError("LLM did not return valid JSON.")
    fake_llm["two"] = _result("s2")

    processing_service.process_unprocessed_emails(user_id)

    assert _rows("SELECT summary, processed FROM emails ORDER BY id") == [
        (None, False),
        ("s2", True),
    ]


@pytest.mark.parametrize("bad_date", [None, "", "next Tuesday", "2026-13-40"])
def test_meeting_with_unusable_date_is_dropped(db, fake_llm, bad_date):
    user_id = _seed(["one"])
    fake_llm["one"] = _result("s1", meetings=[{"title": "Call", "meeting_date": bad_date}])

    processing_service.process_unprocessed_emails(user_id)

    assert _rows("SELECT count(*) FROM meetings") == [(0,)]
    assert _rows("SELECT processed FROM emails") == [(True,)]
