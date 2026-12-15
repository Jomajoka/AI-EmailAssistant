from fastapi import APIRouter, Depends
from datetime import datetime, timezone
from app.auth.dependencies import get_current_user, verify_csrf_token
from app.auth.web_oauth import get_gmail_service
from app.database.db import (
    get_connection,
    insert_email,
    get_last_sync,
    get_stored_message_ids,
    update_last_sync
)
from app.services.gmail_service import get_email, list_message_ids

router = APIRouter()

# Full messages fetched per sync. Anything beyond this is fetched by the next sync.
SYNC_MAX_MESSAGES = 200
# Message ids listed per sync. If more match (e.g. a very busy first week),
# only the newest SYNC_MAX_LISTED are ever imported.
SYNC_MAX_LISTED = 2000


@router.post("/sync")
def sync_emails(
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token)
):
    service = get_gmail_service(user_id)
    last_sync = get_last_sync(user_id)

    print(f"Starting email sync for user_id={user_id}")

    # -------- Build query --------
    if last_sync:
        last_sync_dt = (
            datetime.strptime(last_sync, "%Y-%m-%d %H:%M:%S")
            if isinstance(last_sync, str)
            else last_sync
        )
        # Stored as a naive UTC timestamp; without this .timestamp() reads it as local time.
        if last_sync_dt.tzinfo is None:
            last_sync_dt = last_sync_dt.replace(tzinfo=timezone.utc)

        unix_timestamp = int(last_sync_dt.timestamp()) - 60
        query = f"after:{unix_timestamp}"
    else:
        query = "newer_than:7d"

    # -------- Fetch emails, oldest first --------
    # Gmail lists newest first. Fetching the oldest new messages first means that
    # when the cap is hit, everything left over is newer than last_sync_time below,
    # so the next sync picks it up.
    listed_ids = list_message_ids(service, query=query, limit=SYNC_MAX_LISTED)
    stored_ids = get_stored_message_ids(user_id, listed_ids)
    new_ids = [i for i in reversed(listed_ids) if i not in stored_ids]

    batch_ids = new_ids[:SYNC_MAX_MESSAGES]
    more_available = len(new_ids) > len(batch_ids)

    emails = [get_email(service, message_id) for message_id in batch_ids]
    print(f"Emails fetched for user_id={user_id}: {len(emails)}")

    conn = get_connection()
    cursor = conn.cursor()

    new_count = 0

    try:
        # -------- Insert emails --------
        for email_data in emails:
            insert_email(cursor, user_id, email_data)

            # ✅ count only actual inserts
            if cursor.rowcount > 0:
                new_count += 1

        # -------- Update last sync --------
        now_dt = datetime.now(timezone.utc)

        if emails:
            latest_timestamp = max(email["received_at"] for email in emails)
            latest_dt = datetime.strptime(latest_timestamp, "%Y-%m-%d %H:%M:%S")
            latest_dt = latest_dt.replace(tzinfo=timezone.utc)

            # If messages were left over, only move up to what was fetched.
            new_sync_dt = latest_dt if more_available else max(latest_dt, now_dt)
        else:
            new_sync_dt = now_dt

        new_sync_str = new_sync_dt.strftime("%Y-%m-%d %H:%M:%S")
        update_last_sync(cursor, user_id, new_sync_str)

        conn.commit()

    except Exception:
        print(f"Sync failed for user_id={user_id}")
        raise

    finally:
        conn.close()

    return {
        "message": "Sync completed",
        "new_emails_fetched": new_count,
        "more_available": more_available
    }
