from celery import Celery
from celery.schedules import crontab

from .config import settings

celery_app = Celery(
    "itops",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=True,
    timezone="UTC",
    beat_schedule={
        # Automation workflow #3 from the guide: "Nightly backup -> Verify -> Report"
        "nightly-backup": {
            "task": "app.tasks.run_backup_task",
            "schedule": crontab(hour=2, minute=0),
        },
    },
)
