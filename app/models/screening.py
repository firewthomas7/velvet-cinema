from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Numeric, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Screening(Base):
    __tablename__ = "screenings"

    id: Mapped[int] = mapped_column(primary_key=True)
    movie_id: Mapped[int] = mapped_column(
        ForeignKey("movies.id")
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True
    )
    normal_price: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )
    vip_price: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True
    )
