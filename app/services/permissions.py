from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import ADMIN_IDS
from app.models.staff import Staff, StaffPermission


PERMISSIONS = {
    "view_bookings": "View bookings",
    "manage_bookings": "Manage bookings",
    "verify_payments": "Verify payments",
    "scan_tickets": "Scan QR tickets",
    "manage_movies": "Manage movies",
    "manage_screenings": "Manage screenings",
    "manage_seats": "Manage seat layout",
    "manage_payment_methods": "Manage payment methods",
    "manage_staff": "Manage staff",
    "manage_settings": "Manage cinema settings",
    "view_reports": "View reports",
    "export_reports": "Download Excel reports",
}


def is_superadmin(telegram_id: int) -> bool:
    return telegram_id in ADMIN_IDS


def get_staff(db: Session, telegram_id: int):
    return db.scalar(
        select(Staff).where(
            Staff.telegram_id == telegram_id
        )
    )


def has_permission(
    db: Session,
    telegram_id: int,
    permission: str,
) -> bool:

    # Superadmins have full access.
    if is_superadmin(telegram_id):
        return True

    # Unknown permissions must always be denied.
    if permission not in PERMISSIONS:
        return False

    staff = get_staff(db, telegram_id)

    if not staff or not staff.is_active:
        return False

    setting = db.scalar(
        select(StaffPermission).where(
            StaffPermission.staff_id == staff.id,
            StaffPermission.permission == permission,
        )
    )

    return bool(setting and setting.allowed)


def set_permission(
    db: Session,
    staff_id: int,
    permission: str,
    allowed: bool,
):
    if permission not in PERMISSIONS:
        raise ValueError("Unknown permission")

    setting = db.scalar(
        select(StaffPermission).where(
            StaffPermission.staff_id == staff_id,
            StaffPermission.permission == permission,
        )
    )

    if setting is None:
        setting = StaffPermission(
            staff_id=staff_id,
            permission=permission,
            allowed=allowed,
        )
        db.add(setting)
    else:
        setting.allowed = allowed

    db.commit()
    db.refresh(setting)

    return setting


def add_staff(
    db: Session,
    telegram_id: int,
    name: str,
    role: str = "custom",
):
    if telegram_id in ADMIN_IDS:
        raise ValueError("This user is already a superadmin")

    existing = get_staff(db, telegram_id)

    if existing:
        raise ValueError("This staff member already exists")

    staff = Staff(
        telegram_id=telegram_id,
        name=name,
        role=role,
        is_active=True,
    )

    db.add(staff)
    db.commit()
    db.refresh(staff)

    return staff


def list_staff(db: Session):
    return db.scalars(
        select(Staff).order_by(Staff.id)
    ).all()


def list_permissions(db: Session, staff_id: int):
    staff = db.get(Staff, staff_id)

    if not staff:
        raise ValueError("Staff member not found")

    saved = db.scalars(
        select(StaffPermission).where(
            StaffPermission.staff_id == staff_id
        )
    ).all()

    saved_permissions = {
        item.permission: item.allowed
        for item in saved
    }

    return {
        key: {
            "label": label,
            "allowed": saved_permissions.get(key, False),
        }
        for key, label in PERMISSIONS.items()
    }
