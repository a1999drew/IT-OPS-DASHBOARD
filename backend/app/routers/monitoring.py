from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import record_audit
from ..database import get_db
from ..deps import get_current_user, require_roles
from ..utils import utcnow

router = APIRouter(prefix="/api", tags=["monitoring"])

# Above these thresholds a heartbeat automatically opens an alert — this is
# the "Device offline -> Alert -> Email/Teams" automation workflow condensed
# to something we can actually execute: instead of an email/Teams webhook
# (which needs real credentials this project can't ship with), we write the
# Alert row that a notification channel would be wired to downstream.
CPU_ALERT_THRESHOLD = 90.0
MEM_ALERT_THRESHOLD = 90.0
DISK_ALERT_THRESHOLD = 90.0


@router.get("/devices", response_model=list[schemas.DeviceOut])
def list_devices(
    status: models.DeviceStatus | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.Device)
    if status:
        query = query.filter(models.Device.status == status)
    return query.order_by(models.Device.hostname).all()


@router.post("/devices", response_model=schemas.DeviceOut, status_code=201)
def register_device(
    payload: schemas.DeviceCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician")),
):
    device = models.Device(**payload.model_dump())
    db.add(device)
    db.commit()
    db.refresh(device)
    record_audit(db, user_id=current_user.id, action="CREATE", entity="device",
                 entity_id=device.id, detail=device.hostname)
    return device


@router.get("/devices/{device_id}", response_model=schemas.DeviceOut)
def get_device(
    device_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)
):
    device = db.get(models.Device, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.post("/devices/{device_id}/heartbeat", response_model=schemas.DeviceOut)
def heartbeat(
    device_id: int,
    payload: schemas.HeartbeatIn,
    db: Session = Depends(get_db),
):
    """Unauthenticated on purpose: this is the endpoint a monitoring agent on
    the device itself calls, not a human through the UI. In production it
    would be protected with a per-device API key instead of a user JWT."""
    device = db.get(models.Device, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    device.cpu_usage = payload.cpu_usage
    device.memory_usage = payload.memory_usage
    device.disk_usage = payload.disk_usage
    device.last_heartbeat = utcnow()
    device.status = models.DeviceStatus.online

    breached = []
    if payload.cpu_usage >= CPU_ALERT_THRESHOLD:
        breached.append(f"CPU at {payload.cpu_usage:.0f}%")
    if payload.memory_usage >= MEM_ALERT_THRESHOLD:
        breached.append(f"memory at {payload.memory_usage:.0f}%")
    if payload.disk_usage >= DISK_ALERT_THRESHOLD:
        breached.append(f"disk at {payload.disk_usage:.0f}%")

    if breached:
        device.status = models.DeviceStatus.degraded
        alert = models.Alert(
            device_id=device.id,
            severity=models.AlertSeverity.critical,
            message=f"{device.hostname}: {', '.join(breached)}",
            source="monitoring",
        )
        db.add(alert)

    db.commit()
    db.refresh(device)
    return device


@router.post("/devices/{device_id}/mark-offline", response_model=schemas.DeviceOut)
def mark_offline(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician")),
):
    """Manual trigger for the 'device offline' automation workflow — in a real
    deployment a scheduler would flip this automatically once a device misses
    its expected heartbeat window."""
    device = db.get(models.Device, device_id)
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    device.status = models.DeviceStatus.offline
    alert = models.Alert(
        device_id=device.id,
        severity=models.AlertSeverity.critical,
        message=f"{device.hostname} stopped responding to heartbeats",
        source="monitoring",
    )
    db.add(alert)
    db.commit()
    db.refresh(device)
    return device


@router.get("/alerts", response_model=list[schemas.AlertOut])
def list_alerts(
    acknowledged: bool | None = None,
    severity: models.AlertSeverity | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    query = db.query(models.Alert)
    if acknowledged is not None:
        query = query.filter(models.Alert.acknowledged == acknowledged)
    if severity:
        query = query.filter(models.Alert.severity == severity)
    return query.order_by(models.Alert.created_at.desc()).all()


@router.post("/alerts/{alert_id}/acknowledge", response_model=schemas.AlertOut)
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("admin", "technician", "manager")),
):
    alert = db.get(models.Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    db.commit()
    db.refresh(alert)
    record_audit(db, user_id=current_user.id, action="UPDATE", entity="alert",
                 entity_id=alert.id, detail="Acknowledged")
    return alert
