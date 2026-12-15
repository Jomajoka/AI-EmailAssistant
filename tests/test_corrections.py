import pytest

from app.database.db import get_connection, insert_email
from app.services import processing_service
from tests.conftest import CSRF, log_in, make_user

H = {"X-CSRF-Token": CSRF}


def _llm_result(summary="v1", tasks=("Task A",), meetings=("Meeting A",), category="Work"):
    return {
        "summary": summary, "category": category, "priority": "Low",
        "tasks": [{"title": t} for t in tasks],
        "meetings": [{"title": m, "meeting_date": "2026-12-20"} for m in meetings],
    }


@pytest.fixture
def world(client, monkeypatch):
    state = {"result": _llm_result()}
    monkeypatch.setattr(processing_service, "extract_email_intelligence", lambda *a: _copy(state["result"]))
    user_id = make_user()
    conn = get_connection()
    insert_email(conn.cursor(), user_id, {
        "gmail_message_id": "m1", "thread_id": "t1", "sender": "a@b.c", "subject": "s",
        "body": "b", "snippet": "", "received_at": "2026-12-15 09:00:00",
        "has_attachment": False, "labels": "[]",
    })
    conn.commit()
    conn.close()
    processing_service.process_unprocessed_emails(user_id)
    log_in(client, user_id)
    state["user_id"] = user_id
    return state


def _copy(result):
    return {**result, "tasks": [dict(t) for t in result["tasks"]], "meetings": [dict(m) for m in result["meetings"]]}


def titles(client, kind):
    return sorted(item["title"] for item in client.get(f"/{kind}").json())


def reprocess(client):
    return client.post("/emails/1/reprocess", headers=H)


# ---------- editing ----------


def test_edit_task(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    r = client.patch(f"/tasks/{task_id}", json={"title": "Pay invoice", "due_date": "2026-12-24", "priority": "High"}, headers=H)
    assert r.status_code == 200
    task = client.get("/tasks").json()[0]
    assert (task["title"], task["due_date"], task["priority"]) == ("Pay invoice", "2026-12-24", "High")


def test_edit_validates_fields(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    assert client.patch(f"/tasks/{task_id}", json={"due_date": "Friday"}, headers=H).status_code == 422
    assert client.patch(f"/tasks/{task_id}", json={"title": "  "}, headers=H).status_code == 422
    meeting_id = client.get("/meetings").json()[0]["id"]
    assert client.patch(f"/meetings/{meeting_id}", json={"start_time": "25:00"}, headers=H).status_code == 422
    assert client.patch(f"/meetings/{meeting_id}", json={"meeting_date": None}, headers=H).status_code == 422


def test_edit_meeting(client, world):
    meeting_id = client.get("/meetings").json()[0]["id"]
    r = client.patch(f"/meetings/{meeting_id}", json={"title": "Review", "start_time": "09:30", "end_time": None}, headers=H)
    assert r.status_code == 200
    meeting = client.get("/meetings").json()[0]
    assert (meeting["title"], meeting["start_time"], meeting["end_time"]) == ("Review", "09:30", None)


def test_cannot_touch_another_users_items(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    meeting_id = client.get("/meetings").json()[0]["id"]
    log_in(client, make_user("other@example.com"))
    assert client.patch(f"/tasks/{task_id}", json={"title": "x"}, headers=H).status_code == 404
    assert client.delete(f"/tasks/{task_id}", headers=H).status_code == 404
    assert client.patch(f"/meetings/{meeting_id}", json={"title": "x"}, headers=H).status_code == 404
    assert client.patch("/emails/1", json={"category": "Finance"}, headers=H).status_code == 404
    assert reprocess(client).status_code == 404


def test_dismiss_hides_items(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    meeting_id = client.get("/meetings").json()[0]["id"]
    assert client.delete(f"/tasks/{task_id}", headers=H).status_code == 200
    assert client.delete(f"/meetings/{meeting_id}", headers=H).status_code == 200
    assert client.get("/tasks").json() == []
    assert client.get("/meetings").json() == []


def test_edit_email_category_and_priority(client, world):
    assert client.patch("/emails/1", json={"category": "Finance", "priority": "High"}, headers=H).status_code == 200
    email = client.get("/emails").json()[0]
    assert (email["category"], email["priority"]) == ("Finance", "High")
    assert client.patch("/emails/1", json={"category": "Spam"}, headers=H).status_code == 422


# ---------- re-processing ----------


def test_reprocess_replaces_unedited_results(client, world):
    world["result"] = _llm_result(summary="v2", tasks=("Task B",), meetings=("Meeting B",))
    assert reprocess(client).status_code == 200
    assert client.get("/emails").json()[0]["summary"] == "v2"
    assert titles(client, "tasks") == ["Task B"]
    assert titles(client, "meetings") == ["Meeting B"]


def test_reprocess_keeps_user_edits(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    client.patch(f"/tasks/{task_id}", json={"title": "My wording"}, headers=H)
    client.patch("/emails/1", json={"category": "Finance"}, headers=H)

    world["result"] = _llm_result(summary="v2", tasks=("Task A",), meetings=("Meeting B",), category="Work")
    reprocess(client)

    assert titles(client, "tasks") == ["My wording"]       # edited: kept, no duplicate
    assert titles(client, "meetings") == ["Meeting B"]     # untouched: refreshed
    email = client.get("/emails").json()[0]
    assert (email["summary"], email["category"]) == ("v2", "Finance")


def test_reprocess_does_not_bring_back_dismissed_items(client, world):
    task_id = client.get("/tasks").json()[0]["id"]
    client.delete(f"/tasks/{task_id}", headers=H)
    reprocess(client)
    assert client.get("/tasks").json() == []


def test_reprocess_failure_is_reported(client, world, monkeypatch):
    def fail(*a):
        raise processing_service.LLMError("timed out")

    monkeypatch.setattr(processing_service, "extract_email_intelligence", fail)
    r = reprocess(client)
    assert r.status_code == 502
    assert client.get("/emails").json()[0]["summary"] == "v1"  # previous result kept
