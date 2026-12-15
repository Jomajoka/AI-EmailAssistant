import importlib.util
import pathlib

from app.auth.google import ReauthRequired
from app.database.db import get_connection
from app.security.encryption import encrypt_value
from app.services import processing_service, sync_service
from tests.conftest import make_user
from tests.fake_gmail import FakeGmailService, message, text_part


def _load_script():
    path = pathlib.Path(__file__).parents[1] / "scripts" / "sync_all.py"
    spec = importlib.util.spec_from_file_location("sync_all", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runs_each_connected_user_and_reports(db, monkeypatch):
    ok = make_user("ok@example.com", refresh_token=encrypt_value("r1"), access_token=encrypt_value("a"))
    revoked = make_user("revoked@example.com", refresh_token=encrypt_value("r2"), access_token=encrypt_value("a"))
    make_user("never-connected@example.com")
    busy = make_user("busy@example.com", refresh_token=encrypt_value("r3"), access_token=encrypt_value("a"))
    conn = get_connection()
    conn.cursor().execute("INSERT INTO jobs (user_id, kind, status) VALUES (%s, 'sync_process', 'running')", (busy,))
    conn.commit()
    conn.close()

    def gmail(user_id):
        if user_id == revoked:
            raise ReauthRequired()
        return FakeGmailService([message(f"m{user_id}", text_part("text/plain", "hi"), internal_date="1765789200000")])

    monkeypatch.setattr(sync_service, "get_gmail_service", gmail)
    monkeypatch.setattr(processing_service, "extract_email_intelligence", lambda *a: {
        "summary": "s", "category": "Work", "priority": "Low", "tasks": [], "meetings": [],
    })

    counts = _load_script().run()

    assert counts == {"succeeded": 1, "skipped": 1, "reauth_required": 1, "failed": 0}
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM emails WHERE processed")
    assert cursor.fetchall() == [(ok,)]
    conn.close()
