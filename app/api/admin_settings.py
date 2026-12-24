
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.permissions import has_permission, is_superadmin
from app.services.settings import get_hold_minutes, set_setting
from app.services.audit import log_action

router = APIRouter(prefix="/admin/settings", tags=["Settings"])


def require_settings_permission(db: Session, user: User):
    if not is_superadmin(user.telegram_id) and not has_permission(db, user.telegram_id, "manage_settings"):
        raise HTTPException(403, "Settings management permission required")


class HoldDurationUpdate(BaseModel):
    minutes: int = Field(ge=5, le=120)


@router.get("/hold-duration")
def read_hold_duration(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_settings_permission(db, user)
    return {"hold_minutes": get_hold_minutes(db)}


@router.patch("/hold-duration")
def update_hold_duration(
    data: HoldDurationUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_settings_permission(db, user)

    try:
        set_setting(db, "hold_minutes", str(data.minutes))

        log_action(
            db,
            user.telegram_id,
            "hold_duration_updated",
            "setting",
            "hold_minutes",
            {"minutes": data.minutes},
        )
        db.commit()

        return {
            "message": "Hold duration updated",
            "hold_minutes": data.minutes,
        }

    except Exception:
        db.rollback()
        raise
