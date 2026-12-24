from datetime import datetime, timezone, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import (
    Booking,
    BookingSeat,
    SeatAllocation,
)
from app.models.seat import Seat, SeatRow
from app.models.screening import Screening
from app.models.user import User
from app.services.settings import get_hold_minutes


ACTIVE_ALLOCATION_STATUSES = {
    "held",
    "payment_submitted",
    "confirmed",
}


def utc_now():
    return datetime.now(timezone.utc)


def normalize_datetime(value):
    if value is None:
        return None

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value


def create_booking(
    db: Session,
    telegram_user_id: int,
    screening_id: int,
    seat_ids: list[int],
):
    if not seat_ids:
        raise ValueError("Select at least one seat")

    if len(seat_ids) != len(set(seat_ids)):
        raise ValueError("Duplicate seats are not allowed")

    if len(seat_ids) > 10:
        raise ValueError("Maximum 10 seats per booking")

    now = utc_now()

    try:
        user = db.scalar(
            select(User).where(
                User.telegram_id == telegram_user_id
            )
        )

        if not user:
            raise ValueError("Customer not found")

        screening = db.scalar(
            select(Screening)
            .where(
                Screening.id == screening_id,
                Screening.is_active.is_(True),
            )
            .with_for_update()
        )

        if not screening:
            raise ValueError("Screening is unavailable")

        seats = db.scalars(
            select(Seat)
            .where(
                Seat.id.in_(seat_ids),
                Seat.is_active.is_(True),
            )
            .with_for_update()
        ).all()

        if len(seats) != len(seat_ids):
            raise ValueError("One or more seats are unavailable")

        rows = {
            row.id: row.name
            for row in db.scalars(
                select(SeatRow).where(
                    SeatRow.id.in_({seat.row_id for seat in seats})
                )
            ).all()
        }

        hold_minutes = get_hold_minutes(db)

        booking = Booking(
            booking_number=f"VEL-{uuid4().hex[:12].upper()}",
            user_id=user.id,
            screening_id=screening.id,
            status="held",
            total_amount=Decimal("0.00"),
            hold_expires_at=now + timedelta(
                minutes=hold_minutes
            ),
        )

        db.add(booking)
        db.flush()

        total = Decimal("0.00")

        for seat in seats:
            allocation = db.scalar(
                select(SeatAllocation)
                .where(
                    SeatAllocation.screening_id == screening_id,
                    SeatAllocation.seat_id == seat.id,
                )
                .with_for_update()
            )

            if allocation:
                expired = (
   		 allocation.status == "held"
   		 and allocation.expires_at is not None
    		and normalize_datetime(allocation.expires_at) <= now
		)

                if (
                    allocation.status not in ACTIVE_ALLOCATION_STATUSES
                    or expired
                ):
                    allocation.booking_id = booking.id
                    allocation.status = "held"
                    allocation.expires_at = booking.hold_expires_at
                else:
                    raise ValueError(
                        f"Seat {rows[seat.row_id]}-{seat.number} is already reserved"
                    )

            else:
                allocation = SeatAllocation(
                    screening_id=screening_id,
                    seat_id=seat.id,
                    booking_id=booking.id,
                    status="held",
                    expires_at=booking.hold_expires_at,
                )
                db.add(allocation)

            category = seat.category.lower()

            if category == "vip":
                price = Decimal(str(screening.vip_price))
            else:
                price = Decimal(str(screening.normal_price))

            total += price

            db.add(
                BookingSeat(
                    booking_id=booking.id,
                    seat_id=seat.id,
                    seat_label=f"{rows[seat.row_id]}-{seat.number}",
                    seat_category=category,
                    price=price,
                )
            )

        booking.total_amount = total

        db.commit()
        db.refresh(booking)

        return booking

    except Exception:
        db.rollback()
        raise


def expire_holds(db: Session):
    now = utc_now()

    expired_bookings = db.scalars(
        select(Booking)
        .where(
            Booking.status == "held",
            Booking.hold_expires_at <= now,
        )
        .with_for_update()
    ).all()

    expired_ids = []

    try:
        for booking in expired_bookings:
            booking.status = "expired"

            allocations = db.scalars(
                select(SeatAllocation)
                .where(
                    SeatAllocation.booking_id == booking.id,
                    SeatAllocation.status == "held",
                )
            ).all()

            for allocation in allocations:
                allocation.status = "released"
                allocation.booking_id = None
                allocation.expires_at = None

            expired_ids.append(booking.id)

        db.commit()
        return expired_ids

    except Exception:
        db.rollback()
        raise
