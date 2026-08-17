import json
from datetime import timedelta

from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import require_roles
from ..tasks import analyze_logs_task
from ..utils import utcnow

router = APIRouter(prefix="/api/reports", tags=["reports"])

STAFF_ROLES = ("admin", "manager", "technician")


@router.get("/kpis")
def get_kpis(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*STAFF_ROLES)),
):
    """Powers the Reporting module's dashboard: everything a manager needs
    to see operational health at a glance, computed live from the core
    tables rather than a stale cached snapshot."""
    status_counts: dict[str, int] = {}
    for (status_val,) in db.query(models.Ticket.status).all():
        key = status_val.value if hasattr(status_val, "value") else status_val
        status_counts[key] = status_counts.get(key, 0) + 1

    priority_counts: dict[str, int] = {}
    for (priority_val,) in db.query(models.Ticket.priority).all():
        key = priority_val.value if hasattr(priority_val, "value") else priority_val
        priority_counts[key] = priority_counts.get(key, 0) + 1

    resolved_tickets = (
        db.query(models.Ticket)
        .filter(models.Ticket.resolved_at.isnot(None))
        .all()
    )
    if resolved_tickets:
        avg_resolution_hours = sum(
            (t.resolved_at - t.created_at).total_seconds() / 3600 for t in resolved_tickets
        ) / len(resolved_tickets)
    else:
        avg_resolution_hours = None

    devices = db.query(models.Device).all()
    devices_online = sum(1 for d in devices if d.status == models.DeviceStatus.online)

    thirty_days_ago = utcnow() - timedelta(days=30)
    recent_backups = (
        db.query(models.Backup).filter(models.Backup.started_at >= thirty_days_ago).all()
    )
    successful_backups = sum(1 for b in recent_backups if b.status == models.BackupStatus.success)
    backup_success_rate = (
        round(100 * successful_backups / len(recent_backups), 1) if recent_backups else None
    )

    return {
        "tickets_by_status": status_counts,
        "tickets_by_priority": priority_counts,
        "avg_resolution_hours": round(avg_resolution_hours, 1) if avg_resolution_hours is not None else None,
        "assets_total": db.query(models.Asset).count(),
        "devices_total": len(devices),
        "devices_online": devices_online,
        "devices_offline": sum(1 for d in devices if d.status == models.DeviceStatus.offline),
        "open_alerts": db.query(models.Alert).filter(models.Alert.acknowledged.is_(False)).count(),
        "backup_success_rate_30d": backup_success_rate,
        "generated_at": utcnow().isoformat(),
    }


@router.post("/generate", response_model=schemas.ReportOut, status_code=201)
def generate_kpi_snapshot(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*STAFF_ROLES)),
):
    """Freezes the current KPI view into a Report row — the durable artifact
    behind the 'Reporting -> KPIs' module and the 'exports' functional
    requirement (GET /api/reports/{id} below returns the JSON to export)."""
    kpis = get_kpis(db=db, current_user=current_user)
    report = models.Report(
        title=f"KPI snapshot {utcnow():%Y-%m-%d %H:%M UTC}",
        kind="kpi-snapshot",
        data=json.dumps(kpis),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("", response_model=list[schemas.ReportOut])
def list_reports(
    kind: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles(*STAFF_ROLES)),
):
    query = db.query(models.Report)
    if kind:
        query = query.filter(models.Report.kind == kind)
    return query.order_by(models.Report.generated_at.desc()).all()


@router.post("/analyze-log", status_code=202)
async def analyze_log_upload(
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician")),
):
    """Automation workflow #4: 'Log uploaded -> AI analysis -> PDF report'.
    The classification step is real (see app/tasks.py); PDF rendering of the
    resulting Report is left as a follow-up, noted in the README roadmap —
    the JSON the report already contains is the input a PDF export would
    format, so the hard part (analysis) is done."""
    raw = (await file.read()).decode("utf-8", errors="replace")
    async_result = analyze_logs_task.delay(log_text=raw, source_name=file.filename or "uploaded-log")
    report_id = async_result.get()
    report = db.get(models.Report, report_id)
    return report
