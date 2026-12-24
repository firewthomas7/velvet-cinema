
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.booking import Booking, BookingSeat
from app.models.screening import Screening
from app.models.movie import Movie
from app.services.tickets import generate_ticket_qr

router = APIRouter(prefix="/customer/tickets", tags=["Customer Tickets"])


@router.get("/pending-bookings")
def list_customer_pending_bookings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Return this customer's unpaid/awaiting-review bookings for payment continuation."""
    bookings = db.scalars(
        select(Booking)
        .where(
            Booking.user_id == user.id,
            Booking.status.in_(["held", "payment_submitted", "rejected"]),
        )
        .order_by(Booking.created_at.desc())
    ).all()
    results = []
    for booking in bookings:
        screening = db.get(Screening, booking.screening_id)
        movie = db.get(Movie, screening.movie_id) if screening else None
        results.append({
            "booking_number": booking.booking_number,
            "status": booking.status,
            "movie_title": movie.title_en if movie else "Cinema booking",
            "starts_at": screening.starts_at.isoformat() if screening else None,
            "amount": str(booking.total_amount),
            "hold_expires_at": booking.hold_expires_at.isoformat() if booking.hold_expires_at else None,
        })
    return results


@router.get("")
def list_customer_tickets(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    bookings = db.scalars(
        select(Booking)
        .where(
            Booking.user_id == user.id,
            Booking.status == "confirmed",
        )
        .order_by(Booking.created_at.desc())
    ).all()

    results = []

    for booking in bookings:
        screening = db.get(Screening, booking.screening_id)
        movie = db.get(Movie, screening.movie_id) if screening else None

        seats = db.scalars(
            select(BookingSeat).where(
                BookingSeat.booking_id == booking.id
            )
        ).all()

        results.append({
            "booking_number": booking.booking_number,
            "movie": movie.title_en if movie else "Unknown",\n            "movie_title": movie.title_en if movie else "Unknown",
            "starts_at": screening.starts_at.isoformat() if screening else None,
            "seats": [seat.seat_label for seat in seats],
            "amount": str(booking.total_amount),
            "checked_in": booking.checked_in_at is not None,
        })

    return results


@router.get("/{booking_number}/qr")
def get_customer_ticket_qr(
    booking_number: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    booking = db.scalar(
        select(Booking).where(
            Booking.booking_number == booking_number,
            Booking.user_id == user.id,
        )
    )

    if not booking:
        raise HTTPException(404, "Ticket not found")

    if booking.status != "confirmed" or not booking.qr_token:
        raise HTTPException(400, "Ticket is not available")

    if booking.checked_in_at is not None:
        raise HTTPException(409, "Ticket has already been used")

    qr_image = generate_ticket_qr(booking.qr_token)

    return StreamingResponse(
        qr_image,
        media_type="image/png",
        headers={
            "Content-Disposition": 'inline; filename="velvet-ticket.png"'
        },
    )
