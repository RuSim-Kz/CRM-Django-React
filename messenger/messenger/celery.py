import os
from celery import Celery
from celery.schedules import crontab
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "messenger.settings")

app = Celery("messenger")
app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks()

app.conf.beat_schedule = {
    "refresh_avito_tokens_every_2_hours": {
        "task": "accounts.tasks.refresh_avito_tokens",
        "schedule": crontab(minute=0, hour="*/2"),
    },
}
