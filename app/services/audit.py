
import json

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def log_action(
    db: Session,
    actor_telegram_id: int,
    action: str,
    entity_type: str,
    entity_id=None,
    details=None,
):
    log = AuditLog(
        actor_telegram_id=actor_telegram_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=json.dumps(details, ensure_ascii=False) if details else None,
    )

    db.add(log)
    db.flush()

    return log
