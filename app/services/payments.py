from app.services.storage import verify_payment_screenshot
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking import Booking, SeatAllocation
from app.models.payment import Payment, PaymentMethod
from app.models.staff import Staff
from app.models.user import User
from app.services.permissions import has_permission, is_superadmin
from app.services.audit import log_action
from app.services.tickets import create_ticket_token

def utc_now():
    return datetime.now(timezone.utc)


def normalize_datetime(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def submit_payment(
    db: Session,
    telegram_user_id: int,
    booking_number: str,
    method_id: int,
    transaction_reference: str,
    screenshot_key: str,
):
    try:
        customer = db.scalar(
            select(User).where(User.telegram_id == telegram_user_id)
        )

        if not customer:
            raise ValueError("Customer not found")

        booking = db.scalar(
            select(Booking)
            .where(Booking.booking_number == booking_number)
            .with_for_update()
        )

        if not booking or booking.user_id != customer.id:
            raise ValueError("Booking not found")
        verify_payment_screenshot(
             telegram_user_id,
                screenshot_key,
            )

        if booking.status != "held":
            raise ValueError("Booking is not awaiting payment")

        method = db.get(PaymentMethod, method_id)

        if not method or not method.is_active:
            raise ValueError("Payment method is unavailable")

        if not transaction_reference.strip():
            raise ValueError("Transaction reference is required")

        if not screenshot_key.strip():
            raise ValueError("Payment screenshot is required")

        if (
            booking.hold_expires_at is None
            or normalize_datetime(booking.hold_expires_at) <= utc_now()
        ):
            raise ValueError("Booking hold has expired")

        payment = Payment(
            booking_id=booking.id,
            method_id=method.id,
            amount=Decimal(str(booking.total_amount)),
            transaction_reference=transaction_reference.strip(),
            screenshot_key=screenshot_key.strip(),
            status="submitted",
        )

        booking.status = "payment_submitted"
        booking.hold_expires_at = None

        allocations = db.scalars(
            select(SeatAllocation).where(
                SeatAllocation.booking_id == booking.id
            )
        ).all()

        for allocation in allocations:
            allocation.status = "payment_submitted"
            allocation.expires_at = None

        db.add(payment)
        db.commit()
        db.refresh(payment)

        return payment

    except Exception:
        db.rollback()
        raise


def review_payment(
    db: Session,
    payment_id: int,
    reviewer_telegram_id: int,
    approve: bool,
    note: str = "",
):
    try:
        if not is_superadmin(reviewer_telegram_id) and not has_permission(
            db,
            reviewer_telegram_id,
            "verify_payments",
        ):
            raise PermissionError("You cannot review payments")

        payment = db.scalar(
            select(Payment)
            .where(Payment.id == payment_id)
            .with_for_update()
        )

        if not payment:
            raise ValueError("Payment not found")

        if payment.status != "submitted":
            raise ValueError("Payment has already been reviewed")

        booking = db.scalar(
            select(Booking)
            .where(Booking.id == payment.booking_id)
            .with_for_update()
        )

        if not booking or booking.status != "payment_submitted":
            raise ValueError("Booking is not awaiting payment review")

        payment.status = "approved" if approve else "rejected"
        payment.review_note = note.strip() or None
        payment.reviewed_at = utc_now()

        staff = db.scalar(
            select(Staff).where(
                Staff.telegram_id == reviewer_telegram_id
            )
        )

        payment.reviewed_by = staff.id if staff else None

        allocations = db.scalars(
            select(SeatAllocation).where(
                SeatAllocation.booking_id == booking.id
            )
        ).all()

        if approve:
            booking.status = "confirmed"
            create_ticket_token(booking)

            for allocation in allocations:
                 allocation.status = "confirmed"
                 allocation.expires_at = None
        else:
            booking.status = "rejected"

            for allocation in allocations:
                allocation.status = "released"
                allocation.booking_id = None
                allocation.expires_at = None
        log_action(
          db=db,
          actor_telegram_id=reviewer_telegram_id,
         action="payment_approved" if approve else "payment_rejected",
         entity_type="payment",
         entity_id=payment.id,
         details={
        "booking_number": booking.booking_number,
        "amount": str(payment.amount),
        "review_note": payment.review_note,
    },
)
        db.commit()
        db.refresh(payment)

        return payment

    except Exception:
        db.rollback()
        raise


def list_payment_methods(db: Session):
    return db.scalars(
        select(PaymentMethod)
        .where(PaymentMethod.is_active.is_(True))
        .order_by(PaymentMethod.id)
    ).all()


def add_payment_method(
    db: Session,
    name: str,
    account_name: str,
    account_number: str,
):
    if not name.strip() or not account_name.strip() or not account_number.strip():
        raise ValueError("All payment method fields are required")

    method = PaymentMethod(
        name=name.strip(),
        account_name=account_name.strip(),
        account_number=account_number.strip(),
        is_active=True,
    )

    db.add(method)
    db.commit()
    db.refresh(method)

    return method
