import json
from datetime import datetime, timedelta, timezone

import pytest
from google.auth.exceptions import RefreshError

from app.auth import google, routes, web_oauth
from app.database.db import get_connection
from app.security.encryption import decrypt_value, encrypt_value
from tests.conftest import CSRF, log_in, make_user, session_cookie

FRONTEND = routes.FRONTEND_URL
GMAIL = "https://www.googleapis.com/auth/gmail.readonly"


class FakeCredentials:
    def __init__(self, granted_scopes=(GMAIL,)):
        self.token = "access-token"
        self.refresh_token = "refresh-token"
        self.expiry = datetime(2030, 1, 1)
        self.granted_scopes = list(granted_scopes) if granted_scopes is not None else None


class FakeFlow:
    def __init__(self, credentials=None, fetch_error=None):
        self.credentials = credentials or FakeCredentials()
        self.fetch_error = fetch_error

    def fetch_token(self, code):
        if self.fetch_error:
            raise self.fetch_error


@pytest.fixture
def oauth(monkeypatch):
    state = {"flow": FakeFlow(), "email": "new@example.com"}
    monkeypatch.setattr(routes, "make_flow", lambda state_=None, **kw: state["flow"])

    class Profile:
        def users(self):
            return self

        def getProfile(self, userId):
            return self

        def execute(self):
            return {"emailAddress": state["email"]}

    monkeypatch.setattr(routes, "build", lambda *a, **kw: Profile())
    return state


def callback(client, query, oauth_state="s1"):
    client.cookies.clear()
    client.cookies.set("session", session_cookie({"oauth_state": oauth_state}))
    return client.get(f"/auth/callback?{query}", follow_redirects=False)


def test_user_denies_consent(client, oauth):
    r = callback(client, "error=access_denied&state=s1")
    assert r.status_code == 307
    assert r.headers["location"] == f"{FRONTEND}/login?error=access_denied"


def test_state_mismatch(client, oauth):
    r = callback(client, "code=c&state=other")
    assert r.headers["location"] == f"{FRONTEND}/login?error=invalid_state"


def test_missing_code(client, oauth):
    r = callback(client, "state=s1")
    assert r.headers["location"] == f"{FRONTEND}/login?error=oauth_failed"


def test_token_exchange_failure(client, oauth):
    oauth["flow"] = FakeFlow(fetch_error=ValueError("invalid_grant"))
    r = callback(client, "code=c&state=s1")
    assert r.headers["location"] == f"{FRONTEND}/login?error=oauth_failed"


def test_gmail_scope_not_granted(client, oauth):
    oauth["flow"] = FakeFlow(FakeCredentials(granted_scopes=["openid"]))
    r = callback(client, "code=c&state=s1")
    assert r.headers["location"] == f"{FRONTEND}/login?error=missing_scope"


def test_success_creates_user_and_session(client, oauth):
    r = callback(client, "code=c&state=s1")
    assert r.status_code == 307
    assert r.headers["location"] == FRONTEND
    assert client.get("/me").json()["email"] == "new@example.com"


def test_state_cannot_be_reused(client, oauth):
    callback(client, "code=c&state=s1")
    r = client.get("/auth/callback?code=c&state=s1", follow_redirects=False)
    assert r.headers["location"] == f"{FRONTEND}/login?error=invalid_state"


# ---------- revoked / expired Google access ----------


@pytest.fixture
def google_config(monkeypatch):
    monkeypatch.setenv(
        "GOOGLE_CREDENTIALS",
        json.dumps({"web": {"client_id": "id", "client_secret": "secret",
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token"}}),
    )


def _expired_user():
    return make_user(
        access_token=encrypt_value("old-access"),
        refresh_token=encrypt_value("refresh"),
        token_expiry=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1),
    )


def test_revoked_refresh_token_asks_user_to_sign_in_again(client, google_config, monkeypatch):
    def refresh(self, request):
        raise RefreshError("invalid_grant: Token has been expired or revoked.")

    monkeypatch.setattr(web_oauth.Credentials, "refresh", refresh)
    user_id = _expired_user()
    log_in(client, user_id)

    r = client.post("/sync", headers={"X-CSRF-Token": CSRF})

    assert r.status_code == 401
    assert r.json() == {"detail": "reauth_required"}
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT access_token, refresh_token FROM users WHERE id = %s", (user_id,))
    assert cursor.fetchone() == (None, None)
    conn.close()


def test_other_refresh_errors_keep_the_tokens(client, google_config, monkeypatch):
    # e.g. invalid_client is a server misconfiguration, not the user's fault.
    def refresh(self, request):
        raise RefreshError("invalid_client: The OAuth client was not found.")

    monkeypatch.setattr(web_oauth.Credentials, "refresh", refresh)
    user_id = _expired_user()
    log_in(client, user_id)

    with pytest.raises(RefreshError):
        client.post("/sync", headers={"X-CSRF-Token": CSRF})

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT refresh_token FROM users WHERE id = %s", (user_id,))
    assert decrypt_value(cursor.fetchone()[0]) == "refresh"
    conn.close()


def test_user_without_tokens_must_sign_in_again(client, google_config):
    log_in(client, make_user())
    r = client.post("/sync", headers={"X-CSRF-Token": CSRF})
    assert r.status_code == 401
    assert r.json() == {"detail": "reauth_required"}


def test_scopes_are_defined_once():
    assert web_oauth.SCOPES is google.SCOPES
