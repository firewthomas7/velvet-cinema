from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.services.permissions import PERMISSIONS, has_permission, is_superadmin

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


@router.get("/me")
def admin_identity(db: Session = Depends(get_db), user=Depends(get_current_user)):
    superadmin = is_superadmin(user.telegram_id)
    permissions = {
        key: (True if superadmin else has_permission(db, user.telegram_id, key))
        for key in PERMISSIONS
    }
    return {
        "is_admin": superadmin or any(permissions.values()),
        "is_superadmin": superadmin,
        "name": user.first_name,
        "telegram_id": user.telegram_id,
        "permissions": permissions,
    }
