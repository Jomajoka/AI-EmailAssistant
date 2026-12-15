from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user, verify_csrf_token
from app.services.sync_service import sync_user_emails

router = APIRouter()


@router.post("/sync")
def sync_emails(
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token)
):
    return {"message": "Sync completed", **sync_user_emails(user_id)}
