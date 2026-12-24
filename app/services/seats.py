from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.seat import Seat, SeatRow


VALID_CATEGORIES = {"normal", "vip"}


def create_row(db: Session, name: str, sort_order: int = 0):
    name = name.strip().upper()

    if not name:
        raise ValueError("Row name cannot be empty.")

    existing = db.scalar(
        select(SeatRow).where(SeatRow.name == name)
    )
    if existing:
        raise ValueError("This row already exists.")

    row = SeatRow(name=name, sort_order=sort_order)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def rename_row(db: Session, row_id: int, new_name: str):
    new_name = new_name.strip().upper()

    if not new_name:
        raise ValueError("Row name cannot be empty.")

    row = db.get(SeatRow, row_id)
    if not row:
        raise ValueError("Row not found.")

    duplicate = db.scalar(
        select(SeatRow).where(
            SeatRow.name == new_name,
            SeatRow.id != row_id,
        )
    )
    if duplicate:
        raise ValueError("This row name is already used.")

    row.name = new_name
    db.commit()
    db.refresh(row)
    return row


def delete_empty_row(db: Session, row_id: int):
    row = db.get(SeatRow, row_id)
    if not row:
        raise ValueError("Row not found.")

    if row.seats:
        raise ValueError("Cannot delete a row that contains seats.")

    db.delete(row)
    db.commit()
    return True


def add_seat(
    db: Session,
    row_id: int,
    number: int,
    category: str = "normal",
):
    category = category.strip().lower()

    if number < 1:
        raise ValueError("Seat number must be greater than zero.")

    if category not in VALID_CATEGORIES:
        raise ValueError("Category must be normal or vip.")

    row = db.get(SeatRow, row_id)
    if not row:
        raise ValueError("Row not found.")

    existing = db.scalar(
        select(Seat).where(
            Seat.row_id == row_id,
            Seat.number == number,
        )
    )
    if existing:
        raise ValueError("This seat number already exists in this row.")

    seat = Seat(
        row_id=row_id,
        number=number,
        category=category,
        is_active=True,
    )
    db.add(seat)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("This seat already exists.")

    db.refresh(seat)
    return seat


def update_seat_category(
    db: Session,
    seat_id: int,
    category: str,
):
    category = category.strip().lower()

    if category not in VALID_CATEGORIES:
        raise ValueError("Category must be normal or vip.")

    seat = db.get(Seat, seat_id)
    if not seat:
        raise ValueError("Seat not found.")

    seat.category = category
    db.commit()
    db.refresh(seat)
    return seat


def set_seat_active(db: Session, seat_id: int, active: bool):
    seat = db.get(Seat, seat_id)
    if not seat:
        raise ValueError("Seat not found.")

    seat.is_active = active
    db.commit()
    db.refresh(seat)
    return seat


def list_seating_layout(db: Session):
    rows = db.scalars(
        select(SeatRow).order_by(SeatRow.sort_order, SeatRow.id)
    ).all()

    result = []

    for row in rows:
        seats = db.scalars(
            select(Seat)
            .where(Seat.row_id == row.id)
            .order_by(Seat.number)
        ).all()

        result.append({
            "row_id": row.id,
            "row_name": row.name,
            "seats": [
                {
                    "id": seat.id,
                    "number": seat.number,
                    "label": f"{row.name}{seat.number}",
                    "category": seat.category,
                    "is_active": seat.is_active,
                }
                for seat in seats
            ],
        })

    return result
