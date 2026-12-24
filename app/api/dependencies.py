from fastapi import Header, HTTPException, Depends
from sqlalchemy.orm import Session

from app.core.config import BOT_TOKEN
from app.database.session import get_db
from app.services.telegram_auth import verify_telegram_init_data
from app.models.user import User


def get_telegram_user(
    x_telegram_init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
    db: Session = Depends(get_db),
):
    telegram_user = verify_telegram_init_data(
        x_telegram_init_data,
        BOT_TOKEN,
    )

    if not telegram_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Telegram session",
        )

    user = db.query(User).filter(
        User.telegram_id == telegram_user["id"]
    ).first()

    if user is None:
        user = User(
            telegram_id=telegram_user["id"],
            first_name=telegram_user.get("first_name", "Customer"),
            username=telegram_user.get("username"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    return user
get_current_user = get_telegram_user
