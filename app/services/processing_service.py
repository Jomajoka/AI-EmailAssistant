import logging
from datetime import datetime

import os

from app.database.db import (
    count_unprocessed_emails,
    get_connection,
    get_email_for_processing,
    get_unprocessed_emails,
    insert_meeting,
    insert_task,
    mark_email_processed,
    record_processing_failure,
)
from app.security.encryption import encrypt_value
from app.services.agent_service import (
    LLMError,
    clean_meetings,
    clean_tasks,
    extract_email_intelligence,
)

logger = logging.getLogger(__name__)

# An email that fails this many times is no longer retried (or paid for).
MAX_PROCESS_ATTEMPTS = 3
# Emails per run, so one /process request stays bounded in time and cost.
PROCESS_BATCH_SIZE = int(os.getenv("PROCESS_BATCH_SIZE", "50"))
# First key of the (class, user_id) advisory lock that stops concurrent runs per user.
PROCESS_LOCK_CLASS = 1


class ProcessingAlreadyRunning(Exception):
    pass


def _error_text(exc):
    # LLMError messages are ours. Other messages (e.g. psycopg2) can contain
    # row values, which here means decrypted email content: keep only the type.
    if isinstance(exc, LLMError):
        return f"{type(exc).__name__}: {exc}"[:300]
    return type(exc).__name__


def _replaceable(cursor, table, email_id):
    cursor.execute(
        f"SELECT NOT EXISTS (SELECT 1 FROM {table} WHERE source_email_id = %s AND (user_edited OR dismissed))",
        (email_id,),
    )
    return cursor.fetchone()[0]


def _save_result(email_id, result):
    """Replace one email's extracted data in a single transaction."""
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # If the user edited or dismissed any task (or meeting) of this email,
        # keep that list exactly as they left it: matching new items to edited
        # ones by title would either drop their edit or duplicate the item.
        replace_tasks = _replaceable(cursor, "tasks", email_id)
        replace_meetings = _replaceable(cursor, "meetings", email_id)

        if replace_tasks:
            cursor.execute("DELETE FROM tasks WHERE source_email_id = %s", (email_id,))
        if replace_meetings:
            cursor.execute("DELETE FROM meetings WHERE source_email_id = %s", (email_id,))

        # A category/priority the user chose is kept; the summary is always refreshed.
        cursor.execute("""
            UPDATE emails
            SET summary = %s,
                category = CASE WHEN user_edited THEN category ELSE %s END,
                priority = CASE WHEN user_edited THEN priority ELSE %s END
            WHERE id = %s
        """, (
            encrypt_value(result["summary"]),
            result["category"],
            result["priority"],
            email_id
        ))

        # Already cleaned by validate_output; repeated here because the NOT NULL
        # columns would otherwise abort this email's transaction.
        if replace_tasks:
            for task in clean_tasks(result["tasks"]):
                task["source_email_id"] = email_id
                insert_task(cursor, task)

        if replace_meetings:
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


class EmailNotFound(Exception):
    pass


def _received_at_str(received_at):
    return received_at.strftime("%Y-%m-%d %H:%M:%S") if isinstance(received_at, datetime) else received_at


def process_single_email(user_id, email_id):
    """Re-run extraction for one email now (e.g. after a prompt improvement).

    Raises EmailNotFound, ProcessingAlreadyRunning, or the LLMError from the
    extraction (the previous result is then left unchanged).
    """
    lock_conn = get_connection()
    try:
        cursor = lock_conn.cursor()
        cursor.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", (PROCESS_LOCK_CLASS, user_id))
        if not cursor.fetchone()[0]:
            raise ProcessingAlreadyRunning()

        email = get_email_for_processing(user_id, email_id)
        if email is None:
            raise EmailNotFound()
        _, subject, body, received_at, sender = email

        result = extract_email_intelligence(subject, body, _received_at_str(received_at), sender)
        _save_result(email_id, result)
    finally:
        lock_conn.close()


def process_unprocessed_emails(user_id, on_progress=None):
    """
    Run LLM extraction on up to PROCESS_BATCH_SIZE unprocessed emails, oldest
    first, and store the results.

    Each email is saved in its own transaction, so one failure doesn't undo
    the others. No database connection is held during the LLM call. Failures
    are counted per email, and emails that reach MAX_PROCESS_ATTEMPTS are skipped.

    on_progress(processed, failed), if given, is called after each email.

    Raises ProcessingAlreadyRunning if another run for this user holds the lock.
    Returns {"processed", "failed", "remaining", "gave_up"}.
    """
    lock_conn = get_connection()
    try:
        cursor = lock_conn.cursor()
        cursor.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", (PROCESS_LOCK_CLASS, user_id))
        if not cursor.fetchone()[0]:
            raise ProcessingAlreadyRunning()

        # A transaction-level lock: lock_conn never commits, so it is held until
        # close() rolls back. Unlike a session lock it can't outlive this request
        # on a shared server connection when DATABASE_URL uses a transaction pooler.
        return _process_batch(user_id, on_progress)
    finally:
        lock_conn.close()


def _process_batch(user_id, on_progress=None):
    emails = get_unprocessed_emails(user_id, MAX_PROCESS_ATTEMPTS, PROCESS_BATCH_SIZE)

    processed_count = 0
    failed_count = 0

    for email in emails:
        email_id, subject, body, received_at, sender = email

        try:
            result = extract_email_intelligence(subject, body, _received_at_str(received_at), sender)
            _save_result(email_id, result)
            processed_count += 1

        except Exception as exc:
            failed_count += 1
            logger.warning("Failed to process email %s: %s", email_id, type(exc).__name__)
            record_processing_failure(email_id, _error_text(exc))

        if on_progress:
            on_progress(processed_count, failed_count)

    remaining, gave_up = count_unprocessed_emails(user_id, MAX_PROCESS_ATTEMPTS)
    logger.info(
        "user %s: %s emails analysed, %s failed, %s remaining",
        user_id, processed_count, failed_count, remaining,
    )

    return {
        "processed": processed_count,
        "failed": failed_count,
        "remaining": remaining,
        "gave_up": gave_up,
    }
