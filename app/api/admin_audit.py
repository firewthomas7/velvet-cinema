import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.services.permissions import is_superadmin

router = APIRouter(prefix="/admin/audit", tags=["Audit Log"])


@router.get("")
def list_audit_events(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not is_superadmin(user.telegram_id):
        raise HTTPException(403, "Superadmin access required")

    events = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(200)
    ).all()

    return [
        {
            "id": event.id,
            "actor_telegram_id": event.actor_telegram_id,
            "action": event.action,
            "entity_type": event.entity_type,
            "entity_id": event.entity_id,
            "details": event.details,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in events
    ]
