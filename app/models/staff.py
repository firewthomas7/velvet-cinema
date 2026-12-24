from sqlalchemy import BigInteger, Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    role: Mapped[str] = mapped_column(
        String(30), default="cashier"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True
    )


class StaffPermission(Base):
    __tablename__ = "staff_permissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int] = mapped_column(
        ForeignKey("staff.id", ondelete="CASCADE"),
        index=True
    )
    permission: Mapped[str] = mapped_column(String(80))
    allowed: Mapped[bool] = mapped_column(
        Boolean, default=False
    )
