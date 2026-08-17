from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_audit
from ..database import get_db
from ..deps import require_roles
from ..tasks import run_backup_task

router = APIRouter(prefix="/api/backups", tags=["backups"])


@router.post("/run", response_model=schemas.BackupOut, status_code=202)
def trigger_backup(
    target: str = "database",
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician")),
):
    """Kicks off the same task the nightly scheduler runs at 02:00 UTC.
    Runs synchronously unless a Celery worker + broker are configured (see
    docker-compose.yml), in which case this returns immediately and the row
    below transitions from pending -> success in the background."""
    # `.delay()` returns an AsyncResult. In eager mode (default) the task has
    # already run by the time `.delay()` returns; `.get()` just unwraps the
    # return value (the new Backup row's id) either way.
    async_result = run_backup_task.delay(target=target)
    backup_id = async_result.get()
    backup = db.get(models.Backup, backup_id)
    if not backup:
        raise HTTPException(status_code=500, detail="Backup task did not produce a record")
    record_audit(db, user_id=current_user.id, action="CREATE", entity="backup",
                 entity_id=backup.id, detail=f"Triggered manually, target={target}")
    return backup


@router.get("", response_model=list[schemas.BackupOut])
def list_backups(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician", "manager")),
):
    return db.query(models.Backup).order_by(models.Backup.started_at.desc()).all()


@router.get("/{backup_id}", response_model=schemas.BackupOut)
def get_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician", "manager")),
):
    backup = db.get(models.Backup, backup_id)
    if not backup:
        raise HTTPException(status_code=404, detail="Backup not found")
    return backup
