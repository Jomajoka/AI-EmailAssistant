import psycopg2
import os
from dotenv import load_dotenv
from app.security.encryption import decrypt_value, encrypt_value
load_dotenv()


'''def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        port=os.getenv("DB_PORT")
    )'''

def get_connection():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        email_address TEXT UNIQUE NOT NULL,
        google_id TEXT UNIQUE,
        access_token TEXT,
        refresh_token TEXT,
        token_expiry TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_sync_time TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS emails (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL,
        gmail_message_id TEXT NOT NULL,
        thread_id TEXT,
        sender TEXT,
        subject TEXT,
        body TEXT,
        snippet TEXT,
        received_at TIMESTAMP,
        has_attachment BOOLEAN DEFAULT FALSE,
        labels TEXT,
        summary TEXT,
        category TEXT,
        priority TEXT,
        processed BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, gmail_message_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id SERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT,
        due_date TEXT,
        priority TEXT,
        status TEXT DEFAULT 'pending',
        source_email_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS meetings (
        id SERIAL PRIMARY KEY,
        title TEXT NOT NULL,
        meeting_date TEXT NOT NULL,
        start_time TEXT,
        end_time TEXT,
        description TEXT,
        source_email_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Added after the tables were first created; IF NOT EXISTS keeps this idempotent.
    cursor.execute("""
    ALTER TABLE users
        ADD COLUMN IF NOT EXISTS session_version INTEGER NOT NULL DEFAULT 0
    """)
    cursor.execute("""
    ALTER TABLE emails
        ADD COLUMN IF NOT EXISTS process_attempts INTEGER NOT NULL DEFAULT 0,
        ADD COLUMN IF NOT EXISTS last_error TEXT
    """)

    # User corrections: edited items survive re-processing, dismissed ones stay hidden.
    for table in ("tasks", "meetings"):
        cursor.execute(f"""
        ALTER TABLE {table}
            ADD COLUMN IF NOT EXISTS user_edited BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN IF NOT EXISTS dismissed BOOLEAN NOT NULL DEFAULT FALSE
        """)
    cursor.execute("ALTER TABLE emails ADD COLUMN IF NOT EXISTS user_edited BOOLEAN NOT NULL DEFAULT FALSE")

    # Indexes for the per-user listings and joins.
    cursor.execute("CREATE INDEX IF NOT EXISTS emails_user_received ON emails (user_id, received_at DESC, id DESC)")
    cursor.execute("CREATE INDEX IF NOT EXISTS emails_user_unprocessed ON emails (user_id) WHERE processed = FALSE")
    cursor.execute("CREATE INDEX IF NOT EXISTS tasks_source_email ON tasks (source_email_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS meetings_source_email ON meetings (source_email_id)")

    # Background Sync & Process runs. The partial unique index allows one
    # queued/running job per user, so concurrent starts can't create two.
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id SERIAL PRIMARY KEY,
        user_id INTEGER NOT NULL,
        kind TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        progress JSONB NOT NULL DEFAULT '{}'::jsonb,
        error TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'utc'),
        updated_at TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'utc')
    )
    """)
    cursor.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS jobs_one_active_per_user
    ON jobs (user_id) WHERE status IN ('queued', 'running')
    """)

    conn.commit()
    conn.close()


def get_or_create_user(email_address):
    conn = get_connection()
    cursor = conn.cursor()
    # Insert if not exists
    cursor.execute("""
    INSERT INTO users (email_address)
    VALUES (%s)
    ON CONFLICT (email_address) DO NOTHING
    """, (email_address,))
    conn.commit()
    # Fetch user id
    cursor.execute("""
    SELECT id FROM users WHERE email_address = %s
    """, (email_address,))

    user_id = cursor.fetchone()[0]

    conn.close()
    return user_id


def insert_email(cursor, user_id, email_data):
    sender = encrypt_value(email_data["sender"])
    subject = encrypt_value(email_data["subject"])
    body = encrypt_value(email_data["body"])
    snippet = encrypt_value(email_data["snippet"])

    cursor.execute("""
    INSERT INTO emails (
        user_id,
        gmail_message_id,
        thread_id,
        sender,
        subject,
        body,
        snippet,
        received_at,
        has_attachment,
        labels
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (user_id, gmail_message_id) DO NOTHING
    """, (
        user_id,
        email_data["gmail_message_id"],
        email_data["thread_id"],
        sender,
        subject,
        body,
        snippet,
        email_data["received_at"],
        email_data["has_attachment"],
        email_data["labels"]
    ))


def get_latest_emails(user_id, limit=5):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT sender, subject, received_at, body
    FROM emails
    WHERE user_id = %s
    ORDER BY received_at DESC
    LIMIT %s
    """, (user_id, limit))

    rows = cursor.fetchall()
    conn.close()
    return [
        (
            decrypt_value(sender),
            decrypt_value(subject),
            received_at,
            decrypt_value(body),
        )
        for sender, subject, received_at, body in rows
    ]


def get_user_tokens(user_id):
    """(access_token, refresh_token), decrypted."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT access_token, refresh_token FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
    finally:
        conn.close()
    if not row:
        return None, None
    return decrypt_value(row[0]), decrypt_value(row[1])


def delete_user_data(user_id):
    """Delete the user and everything derived from their mail, in one transaction."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        DELETE FROM tasks WHERE source_email_id IN (SELECT id FROM emails WHERE user_id = %s)
        """, (user_id,))
        cursor.execute("""
        DELETE FROM meetings WHERE source_email_id IN (SELECT id FROM emails WHERE user_id = %s)
        """, (user_id,))
        cursor.execute("DELETE FROM emails WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM jobs WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_last_sync(user_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT last_sync_time
    FROM users
    WHERE id = %s
    """, (user_id,))

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else None


def get_stored_message_ids(user_id, gmail_message_ids):
    """The subset of gmail_message_ids already stored for this user."""
    if not gmail_message_ids:
        return set()

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        SELECT gmail_message_id
        FROM emails
        WHERE user_id = %s AND gmail_message_id = ANY(%s)
        """, (user_id, list(gmail_message_ids)))
        return {row[0] for row in cursor.fetchall()}
    finally:
        conn.close()


def update_last_sync(cursor, user_id, timestamp):
    cursor.execute("""
    UPDATE users
    SET last_sync_time = %s
    WHERE id = %s
    """, (timestamp, user_id))


def get_unprocessed_emails(user_id, max_attempts, limit):
    """Up to `limit` unprocessed emails that haven't failed `max_attempts` times, oldest first."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT id, subject, body, received_at, sender
    FROM emails
    WHERE processed = FALSE AND user_id = %s AND process_attempts < %s
    ORDER BY received_at ASC, id ASC
    LIMIT %s
    """, (user_id, max_attempts, limit))

    rows = cursor.fetchall()
    conn.close()
    return [
        (
            email_id,
            decrypt_value(subject),
            decrypt_value(body),
            received_at,
            decrypt_value(sender),
        )
        for email_id, subject, body, received_at, sender in rows
    ]


def count_unprocessed_emails(user_id, max_attempts):
    """(still to process, given up on after max_attempts failures)"""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        SELECT
            count(*) FILTER (WHERE process_attempts < %s),
            count(*) FILTER (WHERE process_attempts >= %s)
        FROM emails
        WHERE processed = FALSE AND user_id = %s
        """, (max_attempts, max_attempts, user_id))
        return cursor.fetchone()
    finally:
        conn.close()


def record_processing_failure(email_id, error):
    conn = get_connection()
    try:
        conn.cursor().execute("""
        UPDATE emails
        SET process_attempts = process_attempts + 1, last_error = %s
        WHERE id = %s
        """, (error, email_id))
        conn.commit()
    finally:
        conn.close()


def mark_email_processed(cursor, email_id):
    cursor.execute("""
    UPDATE emails
    SET processed = TRUE, last_error = NULL
    WHERE id = %s
    """, (email_id,))


def insert_task(cursor, task):
    cursor.execute("""
    INSERT INTO tasks (
        title,
        description,
        due_date,
        priority,
        source_email_id
    )
    VALUES (%s, %s, %s, %s, %s)
    """, (
        encrypt_value(task["title"]),
        encrypt_value(task.get("description")),
        task.get("due_date"),
        task.get("priority"),
        task.get("source_email_id")
    ))  


def insert_meeting(cursor, meeting):
    cursor.execute("""
    INSERT INTO meetings (
        title,
        meeting_date,
        start_time,
        end_time,
        description,
        source_email_id
    )
    VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        encrypt_value(meeting["title"]),
        meeting["meeting_date"],
        meeting.get("start_time"),
        meeting.get("end_time"),
        encrypt_value(meeting.get("description")),
        meeting.get("source_email_id")
    ))


def _source_email(email_id, subject, sender, thread_id):
    return {
        "id": email_id,
        "subject": decrypt_value(subject),
        "sender": decrypt_value(sender),
        "thread_id": thread_id,
    }


def get_tasks_for_user(user_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT t.id, t.title, t.description, t.due_date, t.priority, t.status,
               e.id, e.subject, e.sender, e.thread_id
        FROM tasks t
        JOIN emails e ON t.source_email_id = e.id
        WHERE e.user_id = %s AND NOT t.dismissed
        ORDER BY t.created_at DESC
    """, (user_id,))

    rows = cursor.fetchall()
    conn.close()
    return [
        (task_id, decrypt_value(title), decrypt_value(description), due_date, priority, status,
         _source_email(email_id, subject, sender, thread_id))
        for task_id, title, description, due_date, priority, status,
            email_id, subject, sender, thread_id in rows
    ]

def get_meetings_for_user(user_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT m.id, m.title, m.meeting_date, m.start_time, m.end_time, m.description,
               e.id, e.subject, e.sender, e.thread_id
        FROM meetings m
        JOIN emails e ON m.source_email_id = e.id
        WHERE e.user_id = %s AND NOT m.dismissed
        ORDER BY m.meeting_date ASC
    """, (user_id,))

    rows = cursor.fetchall()
    conn.close()
    return [
        (meeting_id, decrypt_value(title), meeting_date, start_time, end_time, decrypt_value(description),
         _source_email(email_id, subject, sender, thread_id))
        for meeting_id, title, meeting_date, start_time, end_time, description,
            email_id, subject, sender, thread_id in rows
    ]

def update_task_status(task_id: int, status: str, user_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE tasks
        SET status = %s
        WHERE id = %s
        AND source_email_id IN (
            SELECT id FROM emails WHERE user_id = %s
        )
    """, (status, task_id, user_id))

    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def get_emails_for_user(user_id, limit=20, before=None, category=None, priority=None,
                        since=None, until=None):
    """Newest first. `before` = (received_at, id) of the last email already shown.

    since/until are dates (until inclusive), compared against received_at in UTC.
    """
    conditions = ["user_id = %s"]
    params = [user_id]
    if before is not None:
        conditions.append("(received_at, id) < (%s, %s)")
        params += list(before)
    if category is not None:
        conditions.append("category = %s")
        params.append(category)
    if priority is not None:
        conditions.append("priority = %s")
        params.append(priority)
    if since is not None:
        conditions.append("received_at >= %s")
        params.append(since)
    if until is not None:
        conditions.append("received_at < %s::date + 1")
        params.append(until)

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(f"""
        SELECT id, thread_id, sender, subject, received_at, summary, category, priority
        FROM emails
        WHERE {" AND ".join(conditions)}
        ORDER BY received_at DESC, id DESC
        LIMIT %s
    """, (*params, limit))

    rows = cursor.fetchall()
    conn.close()
    return [
        (
            email_id,
            thread_id,
            decrypt_value(sender),
            decrypt_value(subject),
            received_at,
            decrypt_value(summary),
            category,
            priority,
        )
        for email_id, thread_id, sender, subject, received_at, summary, category, priority in rows
    ]


# ---------- user corrections ----------

_EDITABLE = {
    "tasks": {"title", "description", "due_date", "priority"},
    "meetings": {"title", "description", "meeting_date", "start_time", "end_time"},
    "emails": {"category", "priority"},
}
_ENCRYPTED = {"title", "description"}


def _owned_item_condition(table):
    if table == "emails":
        return "id = %s AND user_id = %s"
    return "id = %s AND NOT dismissed AND source_email_id IN (SELECT id FROM emails WHERE user_id = %s)"


def update_user_item(table, user_id, item_id, fields):
    """Apply a user's edit to a task, meeting or email they own. Returns False if not found."""
    assert set(fields) <= _EDITABLE[table], fields
    assignments = [f"{column} = %s" for column in fields] + ["user_edited = TRUE"]
    values = [encrypt_value(v) if column in _ENCRYPTED else v for column, v in fields.items()]

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE {table} SET {', '.join(assignments)} WHERE {_owned_item_condition(table)}",
            (*values, item_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def dismiss_user_item(table, user_id, item_id):
    """Hide a task or meeting (kept, so re-processing doesn't recreate it). False if not found."""
    assert table in ("tasks", "meetings")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE {table} SET dismissed = TRUE WHERE {_owned_item_condition(table)}",
            (item_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def get_email_for_processing(user_id, email_id):
    """(id, subject, body, received_at, sender) decrypted, or None if not the user's."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        SELECT id, subject, body, received_at, sender
        FROM emails WHERE id = %s AND user_id = %s
        """, (email_id, user_id))
        row = cursor.fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    email_id, subject, body, received_at, sender = row
    return email_id, decrypt_value(subject), decrypt_value(body), received_at, decrypt_value(sender)
