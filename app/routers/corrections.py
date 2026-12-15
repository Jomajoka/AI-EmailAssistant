"""Let users fix what the AI extracted, and re-run extraction for one email."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator

from app.auth.dependencies import get_current_user, verify_csrf_token
from app.database.db import dismiss_user_item, update_user_item
from app.services.agent_service import ALLOWED_CATEGORIES, LLMError, clean_time
from app.services.processing_service import (
    EmailNotFound,
    ProcessingAlreadyRunning,
    process_single_email,
)

router = APIRouter()

Priority = Literal["High", "Medium", "Low"]
Category = Literal[tuple(ALLOWED_CATEGORIES)]


class _Update(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def changes(self):
        """Only the fields the client sent, ready to store."""
        fields = self.model_dump(exclude_unset=True)
        if not fields:
            raise HTTPException(status_code=422, detail="Nothing to update")
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in fields.items()}


def _required_text(value):
    if value is None or not value.strip():
        raise ValueError("must not be empty")
    return value.strip()


def _optional_text(value):
    if value is None:
        return None
    return value.strip() or None


class TaskUpdate(_Update):
    title: str | None = None
    description: str | None = None
    due_date: date | None = None
    priority: Priority | None = None

    _title = field_validator("title")(_required_text)
    _description = field_validator("description")(_optional_text)


class MeetingUpdate(_Update):
    title: str | None = None
    description: str | None = None
    meeting_date: date | None = None
    start_time: str | None = None
    end_time: str | None = None

    _title = field_validator("title")(_required_text)
    _description = field_validator("description")(_optional_text)

    @field_validator("meeting_date")
    @classmethod
    def _date_required(cls, value):
        if value is None:
            raise ValueError("a meeting needs a date")
        return value

    @field_validator("start_time", "end_time")
    @classmethod
    def _time(cls, value):
        if value is None:
            return None
        cleaned = clean_time(value)
        if cleaned is None:
            raise ValueError("use 24-hour HH:MM")
        return cleaned


class EmailUpdate(_Update):
    category: Category | None = None
    priority: Priority | None = None


def _found(ok, what):
    if not ok:
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return {"message": f"{what} updated"}


@router.patch("/tasks/{task_id}")
def edit_task(task_id: int, body: TaskUpdate,
              user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    return _found(update_user_item("tasks", user_id, task_id, body.changes()), "Task")


@router.delete("/tasks/{task_id}")
def dismiss_task(task_id: int,
                 user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    return _found(dismiss_user_item("tasks", user_id, task_id), "Task")


@router.patch("/meetings/{meeting_id}")
def edit_meeting(meeting_id: int, body: MeetingUpdate,
                 user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    return _found(update_user_item("meetings", user_id, meeting_id, body.changes()), "Meeting")


@router.delete("/meetings/{meeting_id}")
def dismiss_meeting(meeting_id: int,
                    user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    return _found(dismiss_user_item("meetings", user_id, meeting_id), "Meeting")


@router.patch("/emails/{email_id}")
def edit_email(email_id: int, body: EmailUpdate,
               user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    return _found(update_user_item("emails", user_id, email_id, body.changes()), "Email")


@router.post("/emails/{email_id}/reprocess")
def reprocess_email(email_id: int,
                    user_id: int = Depends(get_current_user), _csrf: None = Depends(verify_csrf_token)):
    """Run extraction again for one email. Edited and dismissed items are kept."""
    try:
        process_single_email(user_id, email_id)
    except EmailNotFound:
        raise HTTPException(status_code=404, detail="Email not found")
    except ProcessingAlreadyRunning:
        raise HTTPException(status_code=409, detail="Processing is already running")
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=f"Analysis failed: {type(exc).__name__}")
    return {"message": "Email re-analysed"}
