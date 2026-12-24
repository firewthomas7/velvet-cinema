
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.services.permissions import has_permission, is_superadmin
from app.services.reports import get_booking_summary
from app.services.excel_reports import generate_bookings_excel

router = APIRouter(prefix="/admin/reports", tags=["Reports"])


def require_report_permission(db: Session, user: User, permission: str):
    if not is_superadmin(user.telegram_id) and not has_permission(
        db, user.telegram_id, permission
    ):
        raise HTTPException(403, "You do not have report permission")


@router.get("/summary")
def booking_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_report_permission(db, user, "view_reports")
    return get_booking_summary(db)


@router.get("/excel")
def export_bookings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_report_permission(db, user, "export_reports")

    output = generate_bookings_excel(db)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="velvet-cinema-bookings.xlsx"'
        },
    )
