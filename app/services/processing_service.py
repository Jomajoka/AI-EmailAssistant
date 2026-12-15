from datetime import date, datetime

from app.database.db import (
    get_connection,
    get_unprocessed_emails,
    insert_meeting,
    insert_task,
    mark_email_processed,
)
from app.services.agent_service import extract_email_intelligence


def _has_title(item):
    title = item.get("title")
    return isinstance(title, str) and title.strip() != ""


def _is_iso_date(value):
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10  # fromisoformat also accepts e.g. "20261220"


def _valid_tasks(tasks):
    return [t for t in tasks if isinstance(t, dict) and _has_title(t)]


def _valid_meetings(meetings):
    # meetings.meeting_date is NOT NULL, and a meeting without a usable date
    # can't be shown on the calendar, so drop it rather than fail the email.
    return [
        m
        for m in meetings
        if isinstance(m, dict) and _has_title(m) and _is_iso_date(m.get("meeting_date"))
    ]


def _save_result(email_id, result):
    """Replace one email's extracted data in a single transaction."""
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.execute("DELETE FROM tasks WHERE source_email_id = %s", (email_id,))
        cursor.execute("DELETE FROM meetings WHERE source_email_id = %s", (email_id,))

        cursor.execute("""
            UPDATE emails
            SET summary = %s, category = %s, priority = %s
            WHERE id = %s
        """, (
            result["summary"],
            result["category"],
            result["priority"],
            email_id
        ))

        for task in _valid_tasks(result["tasks"]):
            task["source_email_id"] = email_id
            insert_task(cursor, task)

        for meeting in _valid_meetings(result["meetings"]):
            meeting["source_email_id"] = email_id
            insert_meeting(cursor, meeting)

        mark_email_processed(cursor, email_id)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def process_unprocessed_emails(user_id):
    """
    Fetch all unprocessed emails,
    run LLM extraction,
    store results,
    mark them as processed.

    Each email is saved in its own transaction, so one failure doesn't undo
    the others. No database connection is held during the LLM call.
    """

    emails = get_unprocessed_emails(user_id)

    if not emails:
        print("No emails to process.")
        return

    processed_count = 0

    for email in emails:
        email_id, subject, body, received_at, sender = email

        try:
            received_at_str = (
                received_at.strftime("%Y-%m-%d %H:%M:%S")
                if isinstance(received_at, datetime)
                else received_at
            )
            result = extract_email_intelligence(subject, body, received_at_str, sender)
            _save_result(email_id, result)
            processed_count += 1

        except Exception as exc:
            # Type only: exception messages can contain decrypted email content.
            print(f"Failed to process email ID {email_id}: {type(exc).__name__}")
            continue

    print(f"{processed_count} emails analyzed.")
