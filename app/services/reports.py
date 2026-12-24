
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.payment import Payment


def get_booking_summary(db: Session):
    total = db.scalar(
        select(func.count(Booking.id))
    ) or 0

    confirmed = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.status == "confirmed"
        )
    ) or 0

    pending = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.status.in_(["held", "payment_submitted"])
        )
    ) or 0

    rejected = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.status == "rejected"
        )
    ) or 0

    expired = db.scalar(
        select(func.count(Booking.id)).where(
            Booking.status == "expired"
        )
    ) or 0

    revenue = db.scalar(
        select(func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == "approved"
        )
    ) or 0

    return {
        "total_bookings": total,
        "confirmed": confirmed,
        "pending": pending,
        "rejected": rejected,
        "expired": expired,
        "total_revenue": str(revenue),
    }
