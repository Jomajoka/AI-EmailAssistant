from fastapi import APIRouter, Depends, HTTPException
from app.auth.dependencies import get_current_user, verify_csrf_token
from app.services.processing_service import ProcessingAlreadyRunning, process_unprocessed_emails

router = APIRouter()

@router.post("/process")
def process_emails(
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token)
):
    try:
        stats = process_unprocessed_emails(user_id)
    except ProcessingAlreadyRunning:
        raise HTTPException(status_code=409, detail="Processing is already running")
    return {"message": "Processing completed", **stats}
