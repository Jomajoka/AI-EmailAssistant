import pytest

from app import config
from tests.conftest import CSRF, log_in, make_user, session_cookie

# ---------- startup config ----------


def test_missing_secret_key_fails_at_startup(monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(config.ConfigError, match="SECRET_KEY"):
        config.validate_app_config()


def test_production_requires_frontend_and_redirect_urls(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("REDIRECT_URI", raising=False)
    with pytest.raises(config.ConfigError, match="FRONTEND_URL.*REDIRECT_URI"):
        config.validate_app_config()


def test_valid_config_passes(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    config.validate_app_config()


# ---------- CORS ----------


def test_cors_origins_never_include_an_empty_string(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    assert config.cors_origins() == ["http://localhost:3000"]


def test_cors_origins_in_production_exclude_localhost(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://app.example.com/")
    assert config.cors_origins() == ["https://app.example.com"]


# ---------- sessions ----------


def test_session_cookie_lasts_a_week(client):
    log_in(client, make_user())
    response = client.get("/me")
    assert response.status_code == 200
    assert "Max-Age=604800" in response.headers["set-cookie"]


def test_logout_ends_the_users_other_sessions(client):
    user_id = make_user()
    log_in(client, user_id)
    other_device = client.cookies.get("session")

    assert client.post("/logout", headers={"X-CSRF-Token": CSRF}).status_code == 200

    client.cookies.clear()
    client.cookies.set("session", other_device)
    assert client.get("/me").status_code == 401


def test_sessions_from_before_session_version_stay_valid(client):
    # Cookies issued before this change have no session_version key.
    user_id = make_user()
    client.cookies.set("session", session_cookie({"user_id": user_id}))
    assert client.get("/me").status_code == 200
