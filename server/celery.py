import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "server.settings")
app = Celery(
    "litora", broker=os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/1")
)
app.conf.update(worker_prefetch_multiplier=1, task_track_started=True)
app.autodiscover_tasks()


app.conf.beat_schedule = {
    "recover-pending": {"task": "shelf.tasks.recover_pending", "schedule": 300.0}
}
