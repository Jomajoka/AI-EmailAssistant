from fastapi import APIRouter, Depends, Request

from app.auth.dependencies import get_current_user, verify_csrf_token
from app.auth.google import revoke_token
from app.database.db import delete_user_data, get_user_tokens

router = APIRouter()


@router.delete("/me")
def delete_account(
    request: Request,
    user_id: int = Depends(get_current_user),
    _csrf: None = Depends(verify_csrf_token),
):
    """Revoke EmailAssist's Google access and delete every row belonging to the user."""
    access_token, refresh_token = get_user_tokens(user_id)
    revoked = revoke_token(refresh_token or access_token)

    # Delete even if the revoke failed: the user asked for their data to be gone,
    # and they can still remove access at myaccount.google.com/permissions.
    delete_user_data(user_id)
    request.session.clear()

    return {"message": "Account deleted", "google_access_revoked": revoked}
