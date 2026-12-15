"""Run Sync & Process for every user with Google access, e.g. from a cron job.

    python scripts/sync_all.py

Uses the same job code as the dashboard button, so a user's job that is
already running is left alone. Exits non-zero if any user's job failed for a
reason other than needing to sign in again.
"""

import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.database.db import get_connection  # noqa: E402
from app.services.job_service import (  # noqa: E402
    fail_stale_jobs,
    get_job,
    run_sync_process_job,
    start_sync_process_job,
)

logger = logging.getLogger("sync_all")


def users_with_google_access():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE refresh_token IS NOT NULL ORDER BY id")
        return [row[0] for row in cursor.fetchall()]
    finally:
        conn.close()


def run():
    """Returns {"succeeded": n, "skipped": n, "reauth_required": n, "failed": n}."""
    fail_stale_jobs()
    counts = {"succeeded": 0, "skipped": 0, "reauth_required": 0, "failed": 0}

    for user_id in users_with_google_access():
        job, created = start_sync_process_job(user_id)
        if not created:
            counts["skipped"] += 1  # the user's own run is in progress
            continue
        run_sync_process_job(job["id"], user_id)
        job = get_job(user_id, job["id"])
        if job["status"] == "succeeded":
            counts["succeeded"] += 1
        elif job["error"] == "reauth_required":
            counts["reauth_required"] += 1
        else:
            counts["failed"] += 1
            logger.error("user %s: job %s failed: %s", user_id, job["id"], job["error"])

    return counts


def main():
    load_dotenv(ROOT_DIR / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    counts = run()
    logger.info("done: %s", ", ".join(f"{k}={v}" for k, v in counts.items()))
    sys.exit(1 if counts["failed"] else 0)


if __name__ == "__main__":
    main()
