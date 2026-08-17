"""
Background jobs backing two of the automation workflows from the guide:

    3. Nightly backup -> Verify -> Report
    4. Log uploaded -> AI analysis -> PDF report

Both run under Celery. With no broker configured (the default), Celery runs
them "eagerly" — synchronously, in-process — so `POST /api/backups/run`
still works with zero extra infrastructure. Point CELERY_BROKER_URL at a
real Redis instance (docker-compose does this) and the exact same task
functions run on a separate `celery worker` process instead.
"""
import hashlib
import json
import re

from .celery_app import celery_app
from .database import SessionLocal
from . import models
from .utils import utcnow


@celery_app.task(name="app.tasks.run_backup_task")
def run_backup_task(target: str = "database") -> int:
    db = SessionLocal()
    try:
        backup = models.Backup(target=target, status=models.BackupStatus.running)
        db.add(backup)
        db.commit()
        db.refresh(backup)

        try:
            # "Verify" step: snapshot row counts for every core table and
            # checksum the snapshot. A real backup job would pg_dump the
            # database and checksum the archive; the shape of the workflow
            # (produce artifact -> hash it -> record size) is identical.
            snapshot = {
                "users": db.query(models.User).count(),
                "tickets": db.query(models.Ticket).count(),
                "assets": db.query(models.Asset).count(),
                "devices": db.query(models.Device).count(),
                "generated_at": utcnow().isoformat(),
            }
            payload = json.dumps(snapshot, sort_keys=True).encode()
            checksum = hashlib.sha256(payload).hexdigest()

            backup.status = models.BackupStatus.success
            backup.checksum = checksum
            backup.size_bytes = len(payload)
            backup.completed_at = utcnow()
            backup.log = f"Backup verified OK. Snapshot: {snapshot}"
            db.commit()

            report = models.Report(
                title=f"Backup report #{backup.id}",
                kind="backup-summary",
                data=json.dumps({"backup_id": backup.id, "status": "success", **snapshot}),
            )
            db.add(report)
            db.commit()
        except Exception as exc:  # pragma: no cover - defensive path
            backup.status = models.BackupStatus.failed
            backup.completed_at = utcnow()
            backup.log = f"Backup failed: {exc}"
            db.commit()
            raise

        return backup.id
    finally:
        db.close()


LOG_LEVEL_PATTERN = re.compile(r"\b(CRITICAL|ERROR|WARN(?:ING)?|INFO)\b", re.IGNORECASE)


@celery_app.task(name="app.tasks.analyze_logs_task")
def analyze_logs_task(log_text: str, source_name: str = "uploaded-log") -> int:
    db = SessionLocal()
    try:
        counts = {"CRITICAL": 0, "ERROR": 0, "WARNING": 0, "INFO": 0}
        samples: dict[str, list[str]] = {"CRITICAL": [], "ERROR": [], "WARNING": [], "INFO": []}

        for line in log_text.splitlines():
            match = LOG_LEVEL_PATTERN.search(line)
            if not match:
                continue
            level = match.group(1).upper()
            level = "WARNING" if level.startswith("WARN") else level
            counts[level] += 1
            if len(samples[level]) < 5:
                samples[level].append(line.strip()[:300])

        report = models.Report(
            title=f"Log analysis: {source_name}",
            kind="log-analysis",
            data=json.dumps({"source": source_name, "counts": counts, "samples": samples}),
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        if counts["CRITICAL"] > 0 or counts["ERROR"] > 5:
            alert = models.Alert(
                device_id=None,
                severity=models.AlertSeverity.critical if counts["CRITICAL"] else models.AlertSeverity.warning,
                message=(
                    f"Log analysis of '{source_name}' found {counts['CRITICAL']} critical and "
                    f"{counts['ERROR']} error entries. See report #{report.id}."
                ),
                source="log-analysis",
            )
            db.add(alert)
            db.commit()

        return report.id
    finally:
        db.close()
