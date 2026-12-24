from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import DEFAULT_HOLD_MINUTES
from app.models.setting import Setting


def get_setting(db: Session, key: str, default=None):
    setting = db.scalar(
        select(Setting).where(Setting.key == key)
    )
    return setting.value if setting else default


def set_setting(db: Session, key: str, value: str):
    setting = db.scalar(
        select(Setting).where(Setting.key == key)
    )

    if setting is None:
        setting = Setting(key=key, value=str(value))
        db.add(setting)
    else:
        setting.value = str(value)

    db.commit()
    return setting


def get_hold_minutes(db: Session) -> int:
    value = get_setting(
        db,
        "hold_minutes",
        str(DEFAULT_HOLD_MINUTES),
    )

    try:
        minutes = int(value)
    except (TypeError, ValueError):
        minutes = DEFAULT_HOLD_MINUTES

    return max(5, min(minutes, 120))
