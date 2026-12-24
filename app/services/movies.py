
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.movie import Movie
from app.models.screening import Screening


def add_movie(
    db: Session,
    title_en: str,
    title_am: str,
    description: str | None = None,
    poster_url: str | None = None,
):
    title_en = title_en.strip()
    title_am = title_am.strip()

    if not title_en or not title_am:
        raise ValueError("Movie titles in both languages are required.")

    movie = Movie(
        title_en=title_en,
        title_am=title_am,
        description=description,
        poster_url=poster_url,
        is_active=True,
    )

    db.add(movie)
    db.commit()
    db.refresh(movie)
    return movie


def update_movie(
    db: Session,
    movie_id: int,
    title_en: str,
    title_am: str,
    description: str | None,
    poster_url: str | None,
):
    movie = db.get(Movie, movie_id)
    if not movie:
        raise ValueError("Movie not found.")

    if not title_en.strip() or not title_am.strip():
        raise ValueError("Both movie titles are required.")

    movie.title_en = title_en.strip()
    movie.title_am = title_am.strip()
    movie.description = description
    movie.poster_url = poster_url

    db.commit()
    db.refresh(movie)
    return movie


def set_movie_active(db: Session, movie_id: int, active: bool):
    movie = db.get(Movie, movie_id)
    if not movie:
        raise ValueError("Movie not found.")

    movie.is_active = active
    db.commit()
    db.refresh(movie)
    return movie


def list_movies(db: Session, active_only: bool = False):
    query = select(Movie).order_by(Movie.id.desc())

    if active_only:
        query = query.where(Movie.is_active.is_(True))

    return db.scalars(query).all()


def add_screening(
    db: Session,
    movie_id: int,
    starts_at: datetime,
    normal_price: Decimal,
    vip_price: Decimal,
):
    movie = db.get(Movie, movie_id)

    if not movie or not movie.is_active:
        raise ValueError("Active movie not found.")

    if starts_at.tzinfo is None:
        raise ValueError("Screening time must include a timezone.")

    starts_at = starts_at.astimezone(timezone.utc)

    if starts_at <= datetime.now(timezone.utc):
        raise ValueError("Screening must be scheduled in the future.")

    normal_price = Decimal(str(normal_price))
    vip_price = Decimal(str(vip_price))

    if normal_price <= 0 or vip_price <= 0:
        raise ValueError("Ticket prices must be greater than zero.")

    screening = Screening(
        movie_id=movie_id,
        starts_at=starts_at,
        normal_price=normal_price,
        vip_price=vip_price,
        is_active=True,
    )

    db.add(screening)
    db.commit()
    db.refresh(screening)
    return screening


def set_screening_active(db: Session, screening_id: int, active: bool):
    screening = db.get(Screening, screening_id)

    if not screening:
        raise ValueError("Screening not found.")

    if not active:
        # Existing bookings must be handled before cancelling a show.
        from app.models.booking import Booking

        bookings = db.scalars(
            select(Booking).where(
                Booking.screening_id == screening_id,
                Booking.status.in_(["held", "payment_submitted", "confirmed"]),
            )
        ).first()

        if bookings:
            raise ValueError(
                "This screening has bookings. Resolve those bookings before cancelling it."
            )

    screening.is_active = active
    db.commit()
    db.refresh(screening)
    return screening


def list_screenings(db: Session, active_only: bool = False):
    query = select(Screening).order_by(Screening.starts_at)

    if active_only:
        query = query.where(Screening.is_active.is_(True))

    return db.scalars(query).all()


def update_screening(
    db: Session,
    screening_id: int,
    movie_id: int,
    starts_at: datetime,
    normal_price: Decimal,
    vip_price: Decimal,
):
    screening = db.get(Screening, screening_id)
    if not screening:
        raise ValueError("Screening not found.")

    from app.models.booking import Booking

    existing_booking = db.scalar(
        select(Booking.id).where(Booking.screening_id == screening_id).limit(1)
    )
    if existing_booking:
        raise ValueError("This screening already has bookings and cannot be edited.")

    movie = db.get(Movie, movie_id)
    if not movie or not movie.is_active:
        raise ValueError("Active movie not found.")

    if starts_at.tzinfo is None:
        raise ValueError("Screening time must include a timezone.")

    starts_at = starts_at.astimezone(timezone.utc)
    if starts_at <= datetime.now(timezone.utc):
        raise ValueError("Screening must be scheduled in the future.")

    normal_price = Decimal(str(normal_price))
    vip_price = Decimal(str(vip_price))
    if normal_price <= 0 or vip_price <= 0:
        raise ValueError("Ticket prices must be greater than zero.")

    screening.movie_id = movie_id
    screening.starts_at = starts_at
    screening.normal_price = normal_price
    screening.vip_price = vip_price

    db.commit()
    db.refresh(screening)
    return screening
