from app.models.booking import Booking
from app.services.notifications import send_telegram_message
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import UploadFile, File
from app.services.storage import upload_payment_screenshot, create_payment_screenshot_url

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.payment import PaymentMethod, Payment
from app.models.user import User
from app.models.movie import Movie
from app.models.screening import Screening
from app.services.payments import (
    submit_payment,
    review_payment,
    list_payment_methods,
    add_payment_method,
)
from app.services.permissions import has_permission, is_superadmin


router = APIRouter(prefix="/payments", tags=["Payments"])


class PaymentSubmission(BaseModel):
    booking_number: str
    method_id: int
    transaction_reference: str = Field(min_length=1, max_length=150)
    screenshot_key: str = Field(min_length=1, max_length=500)


class PaymentMethodCreate(BaseModel):
    name: str
    account_name: str
    account_number: str


class PaymentMethodUpdate(BaseModel):
    name: str | None = None
    account_name: str | None = None
    account_number: str | None = None
    active: bool | None = None


class PaymentReview(BaseModel):
    approve: bool
    note: str = ""


def require_permission(db, user, permission):
    if is_superadmin(user.telegram_id):
        return

    if not has_permission(db, user.telegram_id, permission):
        raise HTTPException(403, "Permission denied")




@router.get("/{payment_id}/screenshot")
def view_payment_screenshot(
    payment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "verify_payments")
    payment = db.get(Payment, payment_id)
    if not payment or not payment.screenshot_key:
        raise HTTPException(404, "Payment screenshot not found")
    try:
        return {"url": create_payment_screenshot_url(payment.screenshot_key)}
    except ValueError as error:
        raise HTTPException(400, str(error))
    except RuntimeError as error:
        raise HTTPException(503, str(error))


@router.get("/history")
def list_payment_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Return recent payment decisions for the admin payment workspace."""
    require_permission(db, user, "verify_payments")
    rows = db.execute(
        select(Payment, Booking, User, Screening, Movie, PaymentMethod)
        .join(Booking, Booking.id == Payment.booking_id)
        .join(User, User.id == Booking.user_id)
        .join(Screening, Screening.id == Booking.screening_id)
        .join(Movie, Movie.id == Screening.movie_id)
        .join(PaymentMethod, PaymentMethod.id == Payment.method_id)
        .order_by(Payment.created_at.desc())
        .limit(300)
    ).all()
    return [
        {
            "payment_id": payment.id,
            "booking_number": booking.booking_number,
            "customer_name": customer.first_name,
            "customer_phone": customer.phone,
            "customer_telegram_id": customer.telegram_id,
            "movie_title": movie.title_en,
            "screening_starts_at": screening.starts_at.isoformat(),
            "amount": str(payment.amount),
            "payment_method": method.name,
            "account_name": method.account_name,
            "account_number": method.account_number,
            "transaction_reference": payment.transaction_reference,
            "screenshot_key": payment.screenshot_key,
            "status": payment.status,
            "review_note": payment.review_note,
            "submitted_at": payment.created_at.isoformat(),
            "reviewed_at": payment.reviewed_at.isoformat() if payment.reviewed_at else None,
        }
        for payment, booking, customer, screening, movie, method in rows
    ]


@router.get("/pending")
def list_pending_payments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "verify_payments")
    rows = db.execute(
        select(Payment, Booking, User, Screening, Movie, PaymentMethod)
        .join(Booking, Booking.id == Payment.booking_id)
        .join(User, User.id == Booking.user_id)
        .join(Screening, Screening.id == Booking.screening_id)
        .join(Movie, Movie.id == Screening.movie_id)
        .join(PaymentMethod, PaymentMethod.id == Payment.method_id)
        .where(Payment.status == "submitted")
        .order_by(Payment.created_at.asc())
    ).all()
    return [
        {
            "payment_id": payment.id,
            "booking_number": booking.booking_number,
            "customer_name": customer.first_name,
            "customer_telegram_id": customer.telegram_id,
            "movie_title": movie.title_en,
            "screening_starts_at": screening.starts_at.isoformat(),
            "amount": str(payment.amount),
            "payment_method": method.name,
            "account_name": method.account_name,
            "account_number": method.account_number,
            "transaction_reference": payment.transaction_reference,
            "screenshot_key": payment.screenshot_key,
            "submitted_at": payment.created_at.isoformat(),
        }
        for payment, booking, customer, screening, movie, method in rows
    ]


@router.get("/methods")
def get_payment_methods(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    methods = list_payment_methods(db)

    return [
        {
            "id": method.id,
            "name": method.name,
            "account_name": method.account_name,
            "account_number": method.account_number,
        }
        for method in methods
    ]


@router.post("/submit", status_code=201)
def submit_customer_payment(
    data: PaymentSubmission,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        payment = submit_payment(
            db=db,
            telegram_user_id=user.telegram_id,
            booking_number=data.booking_number,
            method_id=data.method_id,
            transaction_reference=data.transaction_reference,
            screenshot_key=data.screenshot_key,
        )

        return {
            "message": "Payment submitted for review",
            "payment_id": payment.id,
            "status": payment.status,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))



@router.get("/methods/manage")
def list_all_payment_methods(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "manage_payment_methods")
    methods = db.scalars(select(PaymentMethod).order_by(PaymentMethod.id)).all()
    return [
        {"id": method.id, "name": method.name, "account_name": method.account_name,
         "account_number": method.account_number, "is_active": method.is_active}
        for method in methods
    ]


@router.patch("/methods/{method_id}")
def update_payment_method(
    method_id: int,
    data: PaymentMethodUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "manage_payment_methods")
    method = db.get(PaymentMethod, method_id)
    if not method:
        raise HTTPException(404, "Payment method not found")
    if data.name is not None:
        if not data.name.strip():
            raise HTTPException(400, "Method name cannot be empty")
        method.name = data.name.strip()
    if data.account_name is not None:
        if not data.account_name.strip():
            raise HTTPException(400, "Account name cannot be empty")
        method.account_name = data.account_name.strip()
    if data.account_number is not None:
        if not data.account_number.strip():
            raise HTTPException(400, "Account number cannot be empty")
        method.account_number = data.account_number.strip()
    if data.active is not None:
        method.is_active = data.active
    db.commit()
    return {"message": "Payment method updated", "id": method.id, "is_active": method.is_active}


@router.post("/methods", status_code=201)
def create_payment_method(
    data: PaymentMethodCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "manage_payment_methods")

    try:
        method = add_payment_method(
            db,
            data.name,
            data.account_name,
            data.account_number,
        )

        return {
            "message": "Payment method created",
            "id": method.id,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))



@router.patch("/{payment_id}/review")
async def review_customer_payment(
    payment_id: int,
    data: PaymentReview,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_permission(db, user, "verify_payments")

    try:
        payment = review_payment(
            db=db,
            payment_id=payment_id,
            reviewer_telegram_id=user.telegram_id,
            approve=data.approve,
            note=data.note,
        )

        booking = db.get(Booking, payment.booking_id)

        if booking:
            customer = db.get(User, booking.user_id)

            if customer:
                if payment.status == "approved":
                    message = (
                        "✅ Payment approved!\n"
                        "Your cinema booking is confirmed.\n"
                        f"Booking number: {booking.booking_number}\n"
                        "Thank you for choosing Velvet Cinema!"
                    )
                else:
                    message = (
                        "❌ Your payment was rejected.\n"
                        f"Booking number: {booking.booking_number}\n"
                        f"Reason: {payment.review_note or 'Please contact our staff.'}\n"
                        "Your reserved seats have been released."
                    )

                try:
                    await send_telegram_message(
                        customer.telegram_id,
                        message,
                    )
                except Exception:
                    pass

        return {
            "message": "Payment reviewed",
            "payment_id": payment.id,
            "status": payment.status,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))

    except PermissionError as error:
        raise HTTPException(403, str(error))

@router.post("/upload-screenshot")
async def upload_screenshot(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content_type = file.content_type or ""

    try:
        file_bytes = await file.read(5 * 1024 * 1024 + 1)

        if len(file_bytes) > 5 * 1024 * 1024:
            raise HTTPException(400, "Image must be smaller than 5 MB")

        screenshot_key = upload_payment_screenshot(
            telegram_user_id=user.telegram_id,
            file_bytes=file_bytes,
            content_type=content_type,
        )

        return {
            "message": "Screenshot uploaded successfully",
            "screenshot_key": screenshot_key,
        }

    except ValueError as error:
        raise HTTPException(400, str(error))

    except RuntimeError as error:
        raise HTTPException(503, str(error))

    finally:
        await file.close()

