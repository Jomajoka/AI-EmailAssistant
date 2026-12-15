from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import datetime
from app.auth.google import SCOPES, ReauthRequired, load_client_config
from app.database.db import get_connection
from app.security.encryption import decrypt_value, encrypt_value


def _clear_tokens(cursor, user_id):
    cursor.execute(
        "UPDATE users SET access_token = NULL, refresh_token = NULL, token_expiry = NULL WHERE id = %s",
        (user_id,),
    )


def get_gmail_service(user_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT access_token, refresh_token, token_expiry
        FROM users
        WHERE id = %s
    """, (user_id,))

    row = cursor.fetchone()

    if not row:
        conn.close()
        raise ReauthRequired()

    access_token, refresh_token, token_expiry = row
    access_token = decrypt_value(access_token)
    refresh_token = decrypt_value(refresh_token)

    if not access_token or not refresh_token:
        conn.close()
        raise ReauthRequired()

    config = load_client_config()

    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=config["web"]["client_id"],
        client_secret=config["web"]["client_secret"],
        scopes=SCOPES,
    )


    # Handle expiry
    if token_expiry:
        # Postgres may return datetime directly
        if isinstance(token_expiry, str):
            expiry_dt = datetime.strptime(token_expiry, "%Y-%m-%d %H:%M:%S")
        else:
            expiry_dt = token_expiry

        creds.expiry = expiry_dt

    # Auto refresh if expired
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError as exc:
            # invalid_grant: the user revoked access or the token expired. Anything
            # else (e.g. invalid_client) is our misconfiguration, so keep the tokens.
            if "invalid_grant" not in str(exc):
                conn.close()
                raise
            _clear_tokens(cursor, user_id)
            conn.commit()
            conn.close()
            raise ReauthRequired() from exc

        cursor.execute("""
            UPDATE users
            SET access_token = %s, token_expiry = %s
            WHERE id = %s
        """, (
            encrypt_value(creds.token),
            creds.expiry,
            user_id
        ))

        conn.commit()

    conn.close()

    service = build("gmail", "v1", credentials=creds)

    return service
