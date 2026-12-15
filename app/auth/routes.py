import logging
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from googleapiclient.discovery import build

from app.auth.dependencies import verify_csrf_token
from app.auth.google import GMAIL_READONLY, make_flow
from app.database.db import get_connection
from app.security.encryption import encrypt_value
import os

logger = logging.getLogger(__name__)

router = APIRouter()

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")


def login_error(code):
    """Send the user back to the login page with an error code it can explain."""
    return RedirectResponse(f"{FRONTEND_URL}/login?{urlencode({'error': code})}")


@router.get("/login")
def login(request: Request):
    flow = make_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent"
    )

    request.session["oauth_state"] = state
    logger.info("OAuth login started")
    return RedirectResponse(authorization_url)


@router.get("/auth/callback")
def auth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    logger.info("OAuth callback received")
    # One use only: a replayed callback URL fails the state check.
    stored_state = request.session.pop("oauth_state", None)

    if error:
        return login_error("access_denied" if error == "access_denied" else "oauth_failed")

    if not stored_state or stored_state != state:
        return login_error("invalid_state")

    if not code:
        return login_error("oauth_failed")

    try:
        flow = make_flow(state=state)
        flow.fetch_token(code=code)
        credentials = flow.credentials
    except Exception as exc:
        logger.warning("OAuth token exchange failed: %s", type(exc).__name__)
        return login_error("oauth_failed")

    granted = credentials.granted_scopes
    if granted is not None and GMAIL_READONLY not in granted:
        return login_error("missing_scope")

    try:
        service = build("gmail", "v1", credentials=credentials)
        profile = service.users().getProfile(userId="me").execute()
    except Exception as exc:
        logger.warning("Gmail profile lookup failed: %s", type(exc).__name__)
        return login_error("oauth_failed")

    email = profile["emailAddress"]
    google_id = email
    access_token = encrypt_value(credentials.token)
    refresh_token = encrypt_value(credentials.refresh_token) if credentials.refresh_token else None

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO users (
            email_address,
            google_id,
            access_token,
            refresh_token,
            token_expiry
        )
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT(email_address) DO UPDATE SET
            access_token = EXCLUDED.access_token,
            refresh_token = COALESCE(EXCLUDED.refresh_token, users.refresh_token),
            token_expiry = EXCLUDED.token_expiry
    """, (
        email,
        google_id,
        access_token,
        refresh_token,
        credentials.expiry.strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()

    cursor.execute(
        "SELECT id, session_version FROM users WHERE email_address = %s",
        (email,)
    )

    user_id, session_version = cursor.fetchone()
    conn.close()

    request.session.clear()
    request.session["user_id"] = user_id
    request.session["session_version"] = session_version
    return RedirectResponse(FRONTEND_URL)


@router.post("/logout")
def logout(request: Request, _csrf: None = Depends(verify_csrf_token)):
    """Log out this user on every device.

    Sessions are signed cookies, so the only way to invalidate copies elsewhere
    (including a stolen one) is to bump the version they were issued with.
    """
    user_id = request.session.get("user_id")
    if user_id:
        conn = get_connection()
        try:
            conn.cursor().execute(
                "UPDATE users SET session_version = session_version + 1 WHERE id = %s",
                (user_id,),
            )
            conn.commit()
        finally:
            conn.close()
    request.session.clear()
    return JSONResponse({"message": "Logged out successfully"})
