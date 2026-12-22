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
    task_default_queue=settings.celery_default_queue,
    task_routes={
        "app.worker.tasks.run_meeting_pipeline": {"queue": settings.celery_ml_queue},
        "app.worker.tasks.flush_usage_counters": {"queue": settings.celery_default_queue},
        "app.worker.tasks.purge_expired_audio_task": {"queue": settings.celery_default_queue},
        "app.worker.tasks.ping": {"queue": settings.celery_default_queue},
    },
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "flush-org-usage-every-minute": {
            "task": "app.worker.tasks.flush_usage_counters",
            "schedule": 60.0,
        },
        "purge-expired-audio-hourly": {
            "task": "app.worker.tasks.purge_expired_audio_task",
            "schedule": 3600.0,
        },
    },
)
