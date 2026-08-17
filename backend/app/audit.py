from sqlalchemy.orm import Session

from . import models


def record_audit(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity: str,
    entity_id: int | None,
    detail: str = "",
) -> models.AuditLog:
    """Every CREATE/UPDATE/DELETE/LOGIN in the API lands here.

    Satisfies the 'audit logs' functional requirement without needing a
    separate logging middleware for every route to hand-roll — routers call
    this once per mutation right after they commit.
    """
    entry = models.AuditLog(
        user_id=user_id, action=action, entity=entity, entity_id=entity_id, detail=detail
    )
    db.add(entry)
    db.commit()
    return entry


def notify(db: Session, *, user_id: int, message: str) -> models.Notification:
    note = models.Notification(user_id=user_id, message=message)
    db.add(note)
    db.commit()
    return note
