from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse

from app.auth.dependencies import get_current_user, verify_csrf_token
from app.services.job_service import (
    get_active_job,
    get_job,
    run_sync_process_job,
    start_sync_process_job,
)

router = APIRouter()


@router.post("/jobs/sync-process")
def start_sync_process(
    background_tasks: BackgroundTasks,
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token),
):
    """Start Sync & Process in the background (202), or return the running job (200)."""
    job, created = start_sync_process_job(user_id)
    if created:
        background_tasks.add_task(run_sync_process_job, job["id"], user_id)
    return JSONResponse(job, status_code=202 if created else 200, background=background_tasks)


@router.get("/jobs/active")
def active_job(user_id: int = Depends(get_current_user)):
    return get_active_job(user_id)


@router.get("/jobs/{job_id}")
def job_status(job_id: int, user_id: int = Depends(get_current_user)):
    job = get_job(user_id, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
