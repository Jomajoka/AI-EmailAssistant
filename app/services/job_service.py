"""Sync & Process as one background job, with progress the UI can poll."""

import logging
import json

import psycopg2.errors

from app.auth.google import ReauthRequired
from app.database.db import count_unprocessed_emails, get_connection
from app.services.processing_service import (
    MAX_PROCESS_ATTEMPTS,
    ProcessingAlreadyRunning,
    process_unprocessed_emails,
)
from app.services.sync_service import sync_user_emails

logger = logging.getLogger(__name__)

KIND_SYNC_PROCESS = "sync_process"
ACTIVE_STATUSES = ("queued", "running")
# A job not updated for this long was killed (e.g. by an instance restart).
STALE_AFTER_MINUTES = 15
# Upper bounds for one job, so it always ends.
MAX_SYNC_ROUNDS = 5
MAX_PROCESS_BATCHES = 10

_COLUMNS = "id, kind, status, progress, error, created_at, updated_at"


def _row_to_job(row):
    if row is None:
        return None
    job_id, kind, status, progress, error, created_at, updated_at = row
    return {
        "id": job_id,
        "kind": kind,
        "status": status,
        "progress": progress,
        "error": error,
        "created_at": created_at.isoformat(timespec="seconds") + "Z",
        "updated_at": updated_at.isoformat(timespec="seconds") + "Z",
    }


def _query_one(sql, params):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        row = cursor.fetchone()
        conn.commit()
        return row
    finally:
        conn.close()


def get_job(user_id, job_id):
    return _row_to_job(_query_one(
        f"SELECT {_COLUMNS} FROM jobs WHERE id = %s AND user_id = %s", (job_id, user_id)
    ))


def get_active_job(user_id):
    return _row_to_job(_query_one(
        f"SELECT {_COLUMNS} FROM jobs WHERE user_id = %s AND status IN %s", (user_id, ACTIVE_STATUSES)
    ))


def fail_stale_jobs(user_id=None):
    """Mark active jobs that stopped updating as failed. All users if user_id is None."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(f"""
            UPDATE jobs SET status = 'failed', error = 'interrupted',
                updated_at = now() AT TIME ZONE 'utc'
            WHERE status IN %s
              AND updated_at < (now() AT TIME ZONE 'utc') - interval '{STALE_AFTER_MINUTES} minutes'
              AND (%s IS NULL OR user_id = %s)
        """, (ACTIVE_STATUSES, user_id, user_id))
        conn.commit()
    finally:
        conn.close()


def start_sync_process_job(user_id):
    """Return (job, created). An existing active job is returned instead of starting another."""
    fail_stale_jobs(user_id)
    try:
        row = _query_one(
            f"INSERT INTO jobs (user_id, kind) VALUES (%s, %s) RETURNING {_COLUMNS}",
            (user_id, KIND_SYNC_PROCESS),
        )
        return _row_to_job(row), True
    except psycopg2.errors.UniqueViolation:
        return get_active_job(user_id), False


def _update(job_id, status=None, progress=None, error=None):
    _query_one("""
        UPDATE jobs SET
            status = COALESCE(%s, status),
            progress = COALESCE(%s::jsonb, progress),
            error = COALESCE(%s, error),
            updated_at = now() AT TIME ZONE 'utc'
        WHERE id = %s
        RETURNING id
    """, (status, json.dumps(progress) if progress is not None else None, error, job_id))


def run_sync_process_job(job_id, user_id):
    """Sync until Gmail has nothing new (bounded), then process in batches (bounded)."""
    progress = {"stage": "syncing", "fetched": 0, "processed": 0, "failed": 0, "total": 0, "remaining": 0}
    _update(job_id, status="running", progress=progress)

    try:
        for _ in range(MAX_SYNC_ROUNDS):
            result = sync_user_emails(user_id)
            progress["fetched"] += result["new_emails_fetched"]
            _update(job_id, progress=progress)
            if not result["more_available"]:
                break

        progress["stage"] = "processing"
        progress["total"], _ = count_unprocessed_emails(user_id, MAX_PROCESS_ATTEMPTS)
        _update(job_id, progress=progress)

        for _ in range(MAX_PROCESS_BATCHES):
            done_before = (progress["processed"], progress["failed"])

            def on_progress(processed, failed, base=done_before):
                progress["processed"], progress["failed"] = base[0] + processed, base[1] + failed
                _update(job_id, progress=progress)

            stats = process_unprocessed_emails(user_id, on_progress=on_progress)
            progress["remaining"] = stats["remaining"]
            if stats["remaining"] == 0 or (stats["processed"] == 0 and stats["failed"] == 0):
                break

        progress["stage"] = "done"
        _update(job_id, status="succeeded", progress=progress)

    except ReauthRequired:
        _update(job_id, status="failed", progress=progress, error="reauth_required")
    except ProcessingAlreadyRunning:
        _update(job_id, status="failed", progress=progress, error="already_running")
    except Exception as exc:
        # Type only: messages can contain email content.
        logger.error("Job %s failed: %s", job_id, type(exc).__name__)
        _update(job_id, status="failed", progress=progress, error=type(exc).__name__)
