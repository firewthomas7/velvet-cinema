from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    DateTime, ForeignKey, Integer, Numeric,
    String, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_number: Mapped[str] = mapped_column(
        String(40), unique=True, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), index=True
    )
    screening_id: Mapped[int] = mapped_column(
        ForeignKey("screenings.id"), index=True
    )

    status: Mapped[str] = mapped_column(
        String(30), default="held", index=True
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )

    hold_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    qr_token: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True
    )

    checked_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


class BookingSeat(Base):
    __tablename__ = "booking_seats"
    __table_args__ = (
        UniqueConstraint(
            "booking_id", "seat_id",
            name="uq_booking_seat"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="CASCADE"),
        index=True
    )
    seat_id: Mapped[int] = mapped_column(
        ForeignKey("seats.id")
    )
    seat_label: Mapped[str] = mapped_column(String(30))
    seat_category: Mapped[str] = mapped_column(String(20))
    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )


class SeatAllocation(Base):
    __tablename__ = "seat_allocations"
    __table_args__ = (
        UniqueConstraint(
            "screening_id", "seat_id",
            name="uq_screening_seat_allocation"
        ),
        Index("ix_allocation_status", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    screening_id: Mapped[int] = mapped_column(
        ForeignKey("screenings.id"), index=True
    )
    seat_id: Mapped[int] = mapped_column(
        ForeignKey("seats.id")
    )
    booking_id: Mapped[int | None] = mapped_column(
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="held"
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
