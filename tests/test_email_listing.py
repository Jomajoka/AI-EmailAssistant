import pytest

from app.database.db import get_connection, insert_email
from tests.conftest import log_in, make_user


def _seed(user_id, rows):
    """rows: (received_at, category, priority)"""
    conn = get_connection()
    cursor = conn.cursor()
    for i, (received_at, category, priority) in enumerate(rows):
        insert_email(cursor, user_id, {
            "gmail_message_id": f"m{i}", "thread_id": f"t{i}", "sender": "a@b.c", "subject": f"s{i}",
            "body": "b", "snippet": "", "received_at": received_at,
            "has_attachment": False, "labels": "[]",
        })
        cursor.execute(
            "UPDATE emails SET category = %s, priority = %s WHERE gmail_message_id = %s",
            (category, priority, f"m{i}"),
        )
    conn.commit()
    conn.close()


@pytest.fixture
def user(client):
    user_id = make_user()
    log_in(client, user_id)
    return user_id


def test_pages_through_all_emails_without_gaps_or_repeats(client, user):
    # Several emails share a timestamp, so the cursor must include the id.
    times = ["2026-12-01 09:00:00"] * 4 + ["2026-12-02 09:00:00"] * 3 + ["2026-12-03 09:00:00"] * 3
    _seed(user, [(t, "Work", "Low") for t in times])

    seen, page = [], client.get("/emails?limit=4").json()
    while page:
        seen += [e["subject"] for e in page]
        last = page[-1]
        page = client.get(
            "/emails", params={"limit": 4, "before_received_at": last["received_at"], "before_id": last["id"]}
        ).json()

    assert sorted(seen) == sorted(f"s{i}" for i in range(10))
    assert len(seen) == 10


def test_newest_first(client, user):
    _seed(user, [("2026-12-01 09:00:00", "Work", "Low"), ("2026-12-03 09:00:00", "Work", "Low")])
    assert [e["subject"] for e in client.get("/emails").json()] == ["s1", "s0"]


def test_filters_by_category_priority_and_date(client, user):
    _seed(user, [
        ("2026-12-01 09:00:00", "Work", "High"),
        ("2026-12-05 09:00:00", "Work", "Low"),
        ("2026-12-05 10:00:00", "Finance", "High"),
        ("2026-12-09 09:00:00", "Work", "High"),
    ])
    subjects = lambda **p: [e["subject"] for e in client.get("/emails", params=p).json()]  # noqa: E731

    assert subjects(category="Work") == ["s3", "s1", "s0"]
    assert subjects(priority="High") == ["s3", "s2", "s0"]
    assert subjects(category="Work", priority="High", since="2026-12-02", until="2026-12-31") == ["s3"]
    assert subjects(until="2026-12-05") == ["s2", "s1", "s0"]  # until is inclusive of that day


def test_rejects_unknown_filter_values(client, user):
    assert client.get("/emails?category=Spam").status_code == 422
    assert client.get("/emails?limit=1000").status_code == 422


def test_default_limit_is_still_20(client, user):
    _seed(user, [(f"2026-12-01 09:{i:02d}:00", "Work", "Low") for i in range(25)])
    assert len(client.get("/emails").json()) == 20
