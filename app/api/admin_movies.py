
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File\nfrom fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.services.permissions import has_permission, is_superadmin\nfrom app.services.storage import upload_movie_poster, get_movie_poster
from app.services.movies import (
    add_movie,
    update_movie,
    set_movie_active,
    list_movies,
    add_screening,
    update_screening,
    set_screening_active,
    list_screenings,
)

router = APIRouter(prefix="/admin", tags=["Movie Management"])


def require_permission(db, user, permission):
    if is_superadmin(user.telegram_id):
        return

    if not has_permission(db, user.telegram_id, permission):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to perform this action.",
        )


class MovieCreate(BaseModel):
    title_en: str = Field(min_length=1, max_length=200)
    title_am: str = Field(min_length=1, max_length=200)
    description: str | None = None
    poster_url: str | None = None


class MovieUpdate(MovieCreate):
    pass


class ActiveUpdate(BaseModel):
    active: bool


class ScreeningCreate(BaseModel):
    movie_id: int
    starts_at: datetime
    normal_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    vip_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


@router.get("/movies")
def movies_list(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    if not is_superadmin(user.telegram_id) and not (
        has_permission(db, user.telegram_id, "manage_movies")
        or has_permission(db, user.telegram_id, "manage_screenings")
    ):
        raise HTTPException(status_code=403, detail="Movie list access denied")
    return [
        {
            "id": movie.id,
            "title_en": movie.title_en,
            "title_am": movie.title_am,
            "description": movie.description,
            "poster_url": movie.poster_url,
            "is_active": movie.is_active,
        }
        for movie in list_movies(db)
    ]


@router.post("/movies")
def movies_create(
    data: MovieCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_movies")

    try:
        movie = add_movie(
            db,
            data.title_en,
            data.title_am,
            data.description,
            data.poster_url,
        )
        return {"success": True, "movie_id": movie.id}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/movies/{movie_id}")
def movies_update(
    movie_id: int,
    data: MovieUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_movies")

    try:
        movie = update_movie(
            db,
            movie_id,
            data.title_en,
            data.title_am,
            data.description,
            data.poster_url,
        )
        return {"success": True, "movie_id": movie.id}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/movies/{movie_id}/status")
def movies_status(
    movie_id: int,
    data: ActiveUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_movies")

    try:
        movie = set_movie_active(db, movie_id, data.active)
        return {"success": True, "active": movie.is_active}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/screenings")
def screenings_list(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_screenings")

    return [
        {
            "id": screening.id,
            "movie_id": screening.movie_id,
            "starts_at": screening.starts_at.isoformat(),
            "normal_price": str(screening.normal_price),
            "vip_price": str(screening.vip_price),
            "is_active": screening.is_active,
        }
        for screening in list_screenings(db)
    ]


@router.post("/screenings")
def screenings_create(
    data: ScreeningCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_screenings")

    try:
        screening = add_screening(
            db,
            data.movie_id,
            data.starts_at,
            data.normal_price,
            data.vip_price,
        )
        return {"success": True, "screening_id": screening.id}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))




@router.put("/screenings/{screening_id}")
def screenings_update(
    screening_id: int,
    data: ScreeningCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_screenings")

    try:
        screening = update_screening(
            db,
            screening_id,
            data.movie_id,
            data.starts_at,
            data.normal_price,
            data.vip_price,
        )
        return {"success": True, "screening_id": screening.id}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/screenings/{screening_id}/status")
def screenings_status(
    screening_id: int,
    data: ActiveUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_screenings")

    try:
        screening = set_screening_active(
            db, screening_id, data.active
        )
        return {"success": True, "active": screening.is_active}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))



@router.post("/movies/poster-upload")
def upload_poster(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    require_permission(db, user, "manage_movies")
    try:
        key = upload_movie_poster(file.file.read(), file.content_type or "")
        return {"poster_url": f"/admin/movies/posters/{key}"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.get("/movies/posters/{object_key:path}")
def serve_movie_poster(object_key: str):
    try:
        image_bytes, content_type = get_movie_poster(object_key)
        return Response(
            content=image_bytes,
            media_type=content_type,
            headers={"Cache-Control": "public, max-age=86400"},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=404, detail="Poster not found")
