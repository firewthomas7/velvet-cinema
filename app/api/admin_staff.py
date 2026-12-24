
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.staff import Staff
from app.services.permissions import (
    PERMISSIONS,
    add_staff,
    list_staff,
    list_permissions,
    set_permission,
    get_staff,
    is_superadmin,
)
from app.services.audit import log_action

router = APIRouter(prefix="/admin/staff", tags=["Staff"])


def require_superadmin(user: User):
    if not is_superadmin(user.telegram_id):
        raise HTTPException(403, "Superadmin access required")


class StaffCreate(BaseModel):
    telegram_id: int
    name: str = Field(min_length=2, max_length=150)
    role: str = "cashier"


class PermissionUpdate(BaseModel):
    permission: str
    allowed: bool


class StaffStatusUpdate(BaseModel):
    is_active: bool


@router.get("")
def get_all_staff(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_superadmin(user)
    return list_staff(db)


@router.get("/permissions")
def get_available_permissions(
    user: User = Depends(get_current_user),
):
    require_superadmin(user)
    return PERMISSIONS

@router.get("/{staff_id}/permissions")
def get_staff_permissions(
    staff_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_superadmin(user)

    staff = db.get(Staff, staff_id)

    if not staff:
        raise HTTPException(404, "Staff not found")

    return list_permissions(db, staff_id)
@router.post("")
def create_staff(
    data: StaffCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_superadmin(user)

    try:
        staff = add_staff(
            db,
            data.telegram_id,
            data.name,
            data.role,
        )

        log_action(
            db,
            user.telegram_id,
            "staff_added",
            "staff",
            staff.id,
            {"telegram_id": staff.telegram_id, "name": staff.name},
        )
        db.commit()

        return {"message": "Staff added", "staff_id": staff.id}

    except ValueError as error:
        db.rollback()
        raise HTTPException(400, str(error))


@router.patch("/{staff_id}/permissions")
def update_staff_permission(
    staff_id: int,
    data: PermissionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_superadmin(user)

    if data.permission not in PERMISSIONS:
        raise HTTPException(400, "Unknown permission")

    staff = db.get(Staff, staff_id)

    if not staff:
        raise HTTPException(404, "Staff not found")

    set_permission(
        db,
        staff_id,
        data.permission,
        data.allowed,
    )

    log_action(
        db,
        user.telegram_id,
        "staff_permission_changed",
        "staff",
        staff_id,
        {
            "permission": data.permission,
            "allowed": data.allowed,
        },
    )
    db.commit()

    return {"message": "Permission updated"}


@router.patch("/{staff_id}/status")
def update_staff_status(
    staff_id: int,
    data: StaffStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_superadmin(user)

    staff = db.get(Staff, staff_id)

    if not staff:
        raise HTTPException(404, "Staff not found")

    staff.is_active = data.is_active

    log_action(
        db,
        user.telegram_id,
        "staff_status_changed",
        "staff",
        staff_id,
        {"is_active": data.is_active},
    )
    db.commit()

    return {"message": "Staff status updated"}
