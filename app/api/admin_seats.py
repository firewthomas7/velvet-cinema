
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.services.permissions import has_permission, is_superadmin
from app.services.seats import (
    create_row,
    rename_row,
    delete_empty_row,
    add_seat,
    update_seat_category,
    set_seat_active,
    list_seating_layout,
)

router = APIRouter(prefix="/admin/seats", tags=["Seat Management"])


def require_seat_permission(db, user):
    if not is_superadmin(user.telegram_id) and not has_permission(db, user.telegram_id, "manage_seats"):
        raise HTTPException(status_code=403, detail="Seat management permission required.")


class RowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    sort_order: int = 0


class RowRename(BaseModel):
    name: str = Field(min_length=1, max_length=20)


class SeatCreate(BaseModel):
    row_id: int
    number: int = Field(ge=1, le=500)
    category: str = "normal"


class SeatCategoryUpdate(BaseModel):
    category: str


class SeatStatusUpdate(BaseModel):
    active: bool


@router.get("/layout")
def get_layout(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    return list_seating_layout(db)


@router.post("/rows")
def add_row(
    data: RowCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        row = create_row(db, data.name, data.sort_order)
        return {"success": True, "row_id": row.id, "name": row.name}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/rows/{row_id}")
def edit_row(
    row_id: int,
    data: RowRename,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        row = rename_row(db, row_id, data.name)
        return {"success": True, "row_id": row.id, "name": row.name}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/rows/{row_id}")
def remove_row(
    row_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        delete_empty_row(db, row_id)
        return {"success": True}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/chairs")
def add_chair(
    data: SeatCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        seat = add_seat(db, data.row_id, data.number, data.category)
        return {"success": True, "seat_id": seat.id}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/chairs/{seat_id}/category")
def change_category(
    seat_id: int,
    data: SeatCategoryUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        seat = update_seat_category(db, seat_id, data.category)
        return {"success": True, "category": seat.category}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/chairs/{seat_id}/status")
def change_seat_status(
    seat_id: int,
    data: SeatStatusUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_seat_permission(db, user)
    try:
        seat = set_seat_active(db, seat_id, data.active)
        return {"success": True, "active": seat.is_active}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
