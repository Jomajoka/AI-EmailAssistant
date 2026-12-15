"""Google OAuth settings shared by the login flow and the Gmail client."""

import logging
import json
import os

import requests
from google_auth_oauthlib.flow import Flow

logger = logging.getLogger(__name__)

# Google's consent screen lets users untick individual scopes. By default oauthlib
# then raises a bare Warning from fetch_token; relaxing it lets the callback check
# granted_scopes and show a clear message instead.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

GMAIL_READONLY = "https://www.googleapis.com/auth/gmail.readonly"
SCOPES = [GMAIL_READONLY]

LOCAL_CLIENT_FILE = "credentials_web.json"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"


class ReauthRequired(Exception):
    """The user's Google access is missing, expired or revoked: they must sign in again."""


def load_client_config():
    """OAuth client config from GOOGLE_CREDENTIALS, or credentials_web.json locally."""
    credentials_json = os.getenv("GOOGLE_CREDENTIALS")
    if credentials_json:
        return json.loads(credentials_json)
    with open(LOCAL_CLIENT_FILE, "r") as f:
        return json.load(f)


def make_flow(state=None):
    return Flow.from_client_config(
        load_client_config(),
        scopes=SCOPES,
        state=state,
        redirect_uri=os.getenv("REDIRECT_URI"),
    )


def revoke_token(token):
    """Revoke a Google token (a refresh token revokes the whole grant). True on success."""
    if not token:
        return False
    try:
        response = requests.post(REVOKE_URL, data={"token": token}, timeout=10)
    except requests.RequestException as exc:
        logger.warning("Google token revoke failed: %s", type(exc).__name__)
        return False
    # 400 means the token was already invalid or revoked, which is the outcome we want.
    return response.status_code in (200, 400)
