import pytest

from app.auth.google import ReauthRequired
from app.database.db import get_connection
from app.services import processing_service, sync_service
from tests.conftest import CSRF, log_in, make_user
from tests.fake_gmail import FakeGmailService, message, text_part

BASE = 1765789200


def _messages(n):
    return [
        message(f"msg-{i}", text_part("text/plain", f"body {i}"), internal_date=str((BASE + 60 * i) * 1000))
        for i in range(n)
    ]


def _execute(sql, params=()):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql, params)
    rows = cursor.fetchall() if cursor.description else None
    conn.commit()
    conn.close()
    return rows


@pytest.fixture
def world(client, monkeypatch):
    """A signed-in user with a fake Gmail inbox and a fake LLM."""
    state = {"messages": _messages(3)}
    monkeypatch.setattr(sync_service, "get_gmail_service", lambda user_id: FakeGmailService(state["messages"]))
    monkeypatch.setattr(processing_service, "extract_email_intelligence", lambda *a: {
        "summary": "s", "category": "Work", "priority": "Low", "tasks": [], "meetings": [],
    })
    state["user_id"] = make_user()
    log_in(client, state["user_id"])
    return state


def start(client):
    return client.post("/jobs/sync-process", headers={"X-CSRF-Token": CSRF})


def test_job_syncs_then_processes(client, world):
    r = start(client)
    assert r.status_code == 202
    job = client.get(f"/jobs/{r.json()['id']}").json()

    assert job["status"] == "succeeded"
    assert job["progress"] == {"stage": "done", "fetched": 3, "processed": 3, "failed": 0, "total": 3, "remaining": 0}
    assert _execute("SELECT count(*) FROM emails WHERE processed") == [(3,)]


def test_job_keeps_syncing_past_the_per_sync_cap(client, world, monkeypatch):
    monkeypatch.setattr(sync_service, "SYNC_MAX_MESSAGES", 10)
    world["messages"] = _messages(25)

    job = client.get(f"/jobs/{start(client).json()['id']}").json()

    assert job["progress"]["fetched"] == 25
    assert job["progress"]["processed"] == 25


def test_only_one_active_job_per_user(client, world):
    [(existing,)] = _execute(
        "INSERT INTO jobs (user_id, kind, status) VALUES (%s, 'sync_process', 'running') RETURNING id",
        (world["user_id"],),
    )
    r = start(client)
    assert r.status_code == 200
    assert r.json()["id"] == existing
    assert _execute("SELECT count(*) FROM jobs") == [(1,)]


def test_stale_active_job_is_replaced(client, world):
    [(stale,)] = _execute(
        """INSERT INTO jobs (user_id, kind, status, updated_at)
           VALUES (%s, 'sync_process', 'running', now() - interval '1 hour') RETURNING id""",
        (world["user_id"],),
    )
    r = start(client)
    assert r.status_code == 202
    assert r.json()["id"] != stale
    assert _execute("SELECT status, error FROM jobs WHERE id = %s", (stale,)) == [("failed", "interrupted")]


def test_jobs_are_private_to_their_user(client, world):
    job_id = start(client).json()["id"]
    log_in(client, make_user("other@example.com"))
    assert client.get(f"/jobs/{job_id}").status_code == 404


def test_reauth_during_job_is_reported(client, world, monkeypatch):
    def needs_reauth(user_id):
        raise ReauthRequired()

    monkeypatch.setattr(sync_service, "get_gmail_service", needs_reauth)
    job = client.get(f"/jobs/{start(client).json()['id']}").json()
    assert (job["status"], job["error"]) == ("failed", "reauth_required")


def test_active_job_endpoint(client, world):
    assert client.get("/jobs/active").json() is None
    [(job_id,)] = _execute(
        "INSERT INTO jobs (user_id, kind, status) VALUES (%s, 'sync_process', 'queued') RETURNING id",
        (world["user_id"],),
    )
    assert client.get("/jobs/active").json()["id"] == job_id


def test_start_requires_csrf(client, world):
    assert client.post("/jobs/sync-process").status_code == 403
