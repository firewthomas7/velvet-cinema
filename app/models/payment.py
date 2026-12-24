from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    DateTime, ForeignKey, Numeric, String, Text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class PaymentMethod(Base):
    __tablename__ = "payment_methods"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    account_name: Mapped[str] = mapped_column(String(150))
    account_number: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id"), index=True
    )
    method_id: Mapped[int] = mapped_column(
        ForeignKey("payment_methods.id")
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )
    transaction_reference: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    screenshot_key: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), default="submitted", index=True
    )

    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("staff.id"), nullable=True
    )
    review_note: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
