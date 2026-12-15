from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, JSONResponse
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from app.auth.dependencies import verify_csrf_token
from app.database.db import get_connection
from app.security.encryption import encrypt_value
import os
import json
from fastapi import Depends

router = APIRouter()

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
REDIRECT_URI = os.getenv("REDIRECT_URI")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

def get_flow(state=None):
    credentials_json = os.getenv("GOOGLE_CREDENTIALS")
    
    if credentials_json:
        # Production — load from environment variable
        credentials_dict = json.loads(credentials_json)
        if state:
            return Flow.from_client_config(
                credentials_dict,
                scopes=SCOPES,
                state=state,
                redirect_uri=REDIRECT_URI,
            )
        return Flow.from_client_config(
            credentials_dict,
            scopes=SCOPES,
            redirect_uri=REDIRECT_URI,
        )
    else:
        # Local development — load from file
        if state:
            return Flow.from_client_secrets_file(
                "credentials_web.json",
                scopes=SCOPES,
                state=state,
                redirect_uri=REDIRECT_URI,
            )
        return Flow.from_client_secrets_file(
            "credentials_web.json",
            scopes=SCOPES,
            redirect_uri=REDIRECT_URI,
        )

@router.get("/login")
def login(request: Request):
    flow = get_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent"
    )

    request.session["oauth_state"] = state
    print("OAuth login started")
    return RedirectResponse(authorization_url)


@router.get("/auth/callback")
def auth_callback(request: Request, code: str, state: str):
    print("OAuth callback received")
    stored_state = request.session.get("oauth_state")

    if not stored_state or stored_state != state:
        return {"error": "Invalid OAuth state"}

    flow = get_flow(state=state)
    flow.fetch_token(code=code)
    credentials = flow.credentials

    service = build("gmail", "v1", credentials=credentials)
    profile = service.users().getProfile(userId="me").execute()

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
