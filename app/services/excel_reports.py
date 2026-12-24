
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingSeat
from app.models.payment import Payment
from app.models.user import User
from app.models.screening import Screening
from app.models.movie import Movie


def generate_bookings_excel(db: Session):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Cinema Bookings"

    headers = [
        "Booking Number",
        "Customer",
        "Telegram ID",
        "Movie",
        "Screening",
        "Seats",
        "Amount",
        "Booking Status",
        "Payment Status",
        "Created At",
    ]

    sheet.append(headers)

    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(
            start_color="263238",
            end_color="263238",
            fill_type="solid",
        )
        cell.alignment = Alignment(horizontal="center")

    bookings = db.scalars(
        select(Booking).order_by(Booking.created_at.desc())
    ).all()

    for booking in bookings:
        customer = db.get(User, booking.user_id)
        screening = db.get(Screening, booking.screening_id)
        movie = db.get(Movie, screening.movie_id) if screening else None

        seats = db.scalars(
            select(BookingSeat).where(
                BookingSeat.booking_id == booking.id
            )
        ).all()

        payment = db.scalar(
            select(Payment)
            .where(Payment.booking_id == booking.id)
            .order_by(Payment.id.desc())
        )

        sheet.append([
            booking.booking_number,
            customer.first_name if customer else "",
            customer.telegram_id if customer else "",
            movie.title_en if movie else "",
            str(screening.starts_at) if screening else "",
            ", ".join(seat.seat_label for seat in seats),
            float(booking.total_amount),
            booking.status,
            payment.status if payment else "Not submitted",
            str(booking.created_at),
        ])

    for column in sheet.columns:
        max_length = max(
            len(str(cell.value or ""))
            for cell in column
        )
        sheet.column_dimensions[column[0].column_letter].width = min(
            max_length + 3,
            35,
        )

    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return output
