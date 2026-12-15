from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.database.db import get_emails_for_user
from app.database.db import get_connection
from app.auth.dependencies import get_current_user, get_or_create_csrf_token, verify_csrf_token
from app.database.db import (
    get_tasks_for_user,
    get_meetings_for_user
)
from app.database.db import update_task_status
from pydantic import BaseModel

class TaskStatusUpdate(BaseModel):
    status: Literal["pending", "completed"]

router = APIRouter()


def utc_iso(value):
    """Timestamps are stored as naive UTC; mark them so browsers don't read them as local time."""
    if not isinstance(value, datetime):
        return value
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat(timespec="seconds") + "Z"


@router.get("/tasks")
def get_tasks(user_id: int = Depends(get_current_user)):
    tasks = get_tasks_for_user(user_id)

    return [
        {
            "id": t[0],
            "title": t[1],
            "description": t[2],
            "due_date": t[3],
            "priority": t[4],
            "status": t[5],
            "source_email": t[6],
        }
        for t in tasks
    ]


@router.patch("/tasks/{task_id}/status")
def patch_task_status(
    task_id: int,
    body: TaskStatusUpdate,
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token)
):
    updated = update_task_status(task_id, body.status, user_id)

    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")

    return { "message": "Task updated successfully" }


@router.get("/meetings")
def get_meetings(user_id: int = Depends(get_current_user)):
    meetings = get_meetings_for_user(user_id)

    return [
        {
            "id": m[0],
            "title": m[1],
            "meeting_date": m[2],
            "start_time": m[3],
            "end_time": m[4],
            "description": m[5],
            "source_email": m[6],
        }
        for m in meetings
    ]

@router.get("/me")
def get_me(request: Request, user_id: int = Depends(get_current_user)):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT email_address, created_at, last_sync_time
        FROM users
        WHERE id = %s
    """, (user_id,))

    row = cursor.fetchone()
    conn.close()

    return {
        "user_id": user_id,
        "email": row[0],
        "created_at": utc_iso(row[1]),
        "last_sync_time": utc_iso(row[2]),
        "csrf_token": get_or_create_csrf_token(request)
    }

Category = Literal["Work", "Personal", "Promotional", "Finance", "Travel", "Social", "Other"]
Priority = Literal["High", "Medium", "Low"]


@router.get("/emails")
def get_emails(
    user_id: int = Depends(get_current_user),
    limit: int = Query(20, ge=1, le=100),
    before_received_at: datetime | None = Query(None, description="received_at of the last email shown"),
    before_id: int | None = Query(None, description="id of the last email shown"),
    category: Category | None = None,
    priority: Priority | None = None,
    since: date | None = None,
    until: date | None = Query(None, description="inclusive"),
):
    """Newest first. For the next page pass the last email's received_at and id."""
    before = None
    if before_received_at is not None and before_id is not None:
        # Stored as naive UTC; the API sends received_at with a Z suffix.
        if before_received_at.tzinfo is not None:
            before_received_at = before_received_at.astimezone(timezone.utc).replace(tzinfo=None)
        before = (before_received_at, before_id)

    emails = get_emails_for_user(
        user_id, limit=limit, before=before, category=category, priority=priority,
        since=since, until=until,
    )

    return [
        {
            "id": e[0],
            "thread_id": e[1],
            "sender": e[2],
            "subject": e[3],
            "received_at": utc_iso(e[4]),
            "summary": e[5],
            "category": e[6],
            "priority": e[7],
        }
        for e in emails
    ]
