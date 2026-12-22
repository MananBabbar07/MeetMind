from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "meetmind",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "flush-org-usage-every-minute": {
            "task": "app.worker.tasks.flush_usage_counters",
            "schedule": 60.0,
        }
    },
)
