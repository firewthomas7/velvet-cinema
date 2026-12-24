
import secrets
from io import BytesIO

import qrcode

from app.models.booking import Booking


def create_ticket_token(booking: Booking):
    if booking.status != "confirmed":
        raise ValueError("Only confirmed bookings can receive tickets")

    if not booking.qr_token:
        booking.qr_token = secrets.token_urlsafe(32)

    return booking.qr_token


def generate_ticket_qr(qr_token: str):
    if not qr_token:
        raise ValueError("Ticket QR token is required")

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(f"VELVET:TICKET:{qr_token}")
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white",
    )

    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)

    return output
