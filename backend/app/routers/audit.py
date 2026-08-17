from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import require_roles

router = APIRouter(prefix="/api/audit-logs", tags=["audit"])


@router.get("", response_model=list[schemas.AuditLogOut])
def list_audit_logs(
    entity: str | None = None,
    user_id: int | None = None,
    since: datetime | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin")),
):
    query = db.query(models.AuditLog)
    if entity:
        query = query.filter(models.AuditLog.entity == entity)
    if user_id:
        query = query.filter(models.AuditLog.user_id == user_id)
    if since:
        query = query.filter(models.AuditLog.created_at >= since)
    return (
        query.order_by(models.AuditLog.created_at.desc()).offset(skip).limit(min(limit, 500)).all()
    )
