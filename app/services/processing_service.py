from datetime import datetime

from app.database.db import (
    get_connection,
    get_unprocessed_emails,
    insert_meeting,
    insert_task,
    mark_email_processed,
)
from app.services.agent_service import (
    clean_meetings,
    clean_tasks,
    extract_email_intelligence,
)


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

        # Already cleaned by validate_output; repeated here because the NOT NULL
        # columns would otherwise abort this email's transaction.
        for task in clean_tasks(result["tasks"]):
            task["source_email_id"] = email_id
            insert_task(cursor, task)

        for meeting in clean_meetings(result["meetings"]):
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
