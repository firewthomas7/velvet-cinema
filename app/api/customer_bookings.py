
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.booking import SeatAllocation
from app.models.movie import Movie
from app.models.screening import Screening
from app.models.seat import Seat, SeatRow
from app.models.user import User
from app.services.bookings import create_booking


router = APIRouter(prefix="/customer", tags=["Customer"])


class BookingCreate(BaseModel):
    screening_id: int
    seat_ids: list[int] = Field(min_length=1, max_length=10)


def utc_now():
    return datetime.now(timezone.utc)


def normalize_datetime(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@router.get("/screenings")
def customer_screenings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    screenings = db.execute(
        select(Screening, Movie)
        .join(Movie, Movie.id == Screening.movie_id)
        .where(
            Screening.is_active.is_(True),
            Movie.is_active.is_(True),
            Screening.starts_at > utc_now(),
        )
        .order_by(Screening.starts_at)
    ).all()

    return [
        {
            "screening_id": screening.id,
            "movie_id": movie.id,
            "title_en": movie.title_en,
            "title_am": movie.title_am,
            "poster_url": movie.poster_url,
            "starts_at": screening.starts_at,
            "normal_price": screening.normal_price,
            "vip_price": screening.vip_price,
        }
        for screening, movie in screenings
    ]


@router.get("/screenings/{screening_id}/seats")
def customer_seats(
    screening_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    screening = db.scalar(
        select(Screening).where(
            Screening.id == screening_id,
            Screening.is_active.is_(True),
        )
    )

    if not screening:
        raise HTTPException(404, "Screening not found")

    now = utc_now()

    rows = db.scalars(
        select(SeatRow).order_by(
            SeatRow.sort_order,
            SeatRow.id,
        )
    ).all()

    result = []

    for row in rows:
        seats = db.scalars(
            select(Seat)
            .where(
                Seat.row_id == row.id,
                Seat.is_active.is_(True),
            )
            .order_by(Seat.number)
        ).all()

        row_seats = []

        for seat in seats:
            allocation = db.scalar(
                select(SeatAllocation).where(
                    SeatAllocation.screening_id == screening_id,
                    SeatAllocation.seat_id == seat.id,
                )
            )

            available = True

            if allocation:
                if allocation.status in {
                    "held",
                    "payment_submitted",
                    "confirmed",
                }:
                    if allocation.status == "held":
                        expires = allocation.expires_at
                        available = (
                            expires is not None
                            and normalize_datetime(expires) <= now
                        )
                    else:
                        available = False

            row_seats.append({
                "id": seat.id,
                "number": seat.number,
                "label": f"{row.name}-{seat.number}",
                "category": seat.category,
                "available": available,
            })

        result.append({
            "row": row.name,
            "seats": row_seats,
        })

    return result


@router.post("/bookings", status_code=201)
def customer_create_booking(
    data: BookingCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        booking = create_booking(
            db=db,
            telegram_user_id=user.telegram_id,
            screening_id=data.screening_id,
            seat_ids=data.seat_ids,
        )

        return {
            "message": "Seats reserved successfully",
            "booking_number": booking.booking_number,
            "status": booking.status,
            "total_amount": str(booking.total_amount),
            "hold_expires_at": booking.hold_expires_at,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )
