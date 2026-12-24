from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.booking import Booking, SeatAllocation
from app.models.user import User
from app.models.screening import Screening
from app.models.movie import Movie

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.services.permissions import PERMISSIONS, has_permission, is_superadmin
from app.services.audit import log_action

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


@router.get("/bookings")
def admin_bookings(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not is_superadmin(user.telegram_id) and not (
        has_permission(db, user.telegram_id, "view_bookings")
        or has_permission(db, user.telegram_id, "manage_bookings")
    ):
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Booking access denied")
    rows = db.execute(
        select(Booking, User, Screening, Movie)
        .join(User, User.id == Booking.user_id)
        .join(Screening, Screening.id == Booking.screening_id)
        .join(Movie, Movie.id == Screening.movie_id)
        .order_by(Booking.created_at.desc())
        .limit(300)
    ).all()
    return [
        {
            "booking_number": booking.booking_number,
            "customer_name": customer.first_name,
            "customer_telegram_id": customer.telegram_id,
            "customer_phone": customer.phone,
            "customer_username": customer.username,
            "movie_title": movie.title_en,
            "starts_at": screening.starts_at.isoformat(),
            "status": booking.status,
            "total_amount": str(booking.total_amount),
            "created_at": booking.created_at.isoformat(),
            "hold_expires_at": booking.hold_expires_at.isoformat() if booking.hold_expires_at else None,
            "checked_in": booking.checked_in_at is not None,
        }
        for booking, customer, screening, movie in rows
    ]


@router.post("/bookings/{booking_number}/cancel")
def cancel_held_booking(
    booking_number: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    if not is_superadmin(user.telegram_id) and not has_permission(
        db, user.telegram_id, "manage_bookings"
    ):
        raise HTTPException(status_code=403, detail="Booking management permission required")

    booking = db.scalar(
        select(Booking)
        .where(Booking.booking_number == booking_number)
        .with_for_update()
    )
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.status != "held":
        raise HTTPException(
            status_code=409,
            detail="Only unpaid held bookings can be cancelled here. Review submitted payments from the Payments tab.",
        )

    try:
        booking.status = "cancelled"
        allocations = db.scalars(
            select(SeatAllocation)
            .where(
                SeatAllocation.booking_id == booking.id,
                SeatAllocation.status == "held",
            )
            .with_for_update()
        ).all()
        for allocation in allocations:
            allocation.status = "released"
            allocation.booking_id = None
            allocation.expires_at = None

        log_action(
            db,
            user.telegram_id,
            "booking_cancelled_by_staff",
            "booking",
            booking.id,
            {"booking_number": booking.booking_number},
        )
        db.commit()
        return {"message": "Booking cancelled and seats released"}
    except Exception:
        db.rollback()
        raise
