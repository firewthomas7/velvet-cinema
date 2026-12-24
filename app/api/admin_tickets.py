
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.booking import Booking
from app.services.permissions import has_permission, is_superadmin
from app.services.audit import log_action

router = APIRouter(prefix="/admin/tickets", tags=["Tickets"])


class TicketScan(BaseModel):
    qr_token: str = Field(min_length=10, max_length=200)


def require_scan_permission(db: Session, user: User):
    if not is_superadmin(user.telegram_id) and not has_permission(
        db,
        user.telegram_id,
        "scan_tickets",
    ):
        raise HTTPException(403, "You cannot scan tickets")


@router.post("/scan")
def scan_ticket(
    data: TicketScan,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_scan_permission(db, user)

    token = data.qr_token.strip()

    if token.startswith("VELVET:TICKET:"):
        token = token.removeprefix("VELVET:TICKET:")

    try:
        booking = db.scalar(
            select(Booking)
            .where(Booking.qr_token == token)
            .with_for_update()
        )

        if not booking:
            raise HTTPException(404, "Invalid ticket")

        if booking.status != "confirmed":
            raise HTTPException(400, "Booking is not confirmed")

        if booking.checked_in_at is not None:
            raise HTTPException(409, "Ticket has already been used")

        booking.checked_in_at = datetime.now(timezone.utc)

        log_action(
            db,
            user.telegram_id,
            "ticket_checked_in",
            "booking",
            booking.id,
            {"booking_number": booking.booking_number},
        )

        db.commit()

        return {
            "message": "Ticket accepted",
            "booking_number": booking.booking_number,
            "checked_in": True,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise
