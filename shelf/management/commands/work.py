import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from shelf.models import Variant
from shelf.jobs import process


class Command(BaseCommand):
    help = "Process the durable local generation queue"

    def handle(self, *args, **kwargs):
        import logging

        logger = logging.getLogger(__name__)
        while True:
            close_old_connections()
            ids = list(
                Variant.objects.filter(status__in=["pending", "processing"])
                .order_by("created")
                .values_list("id", flat=True)[:20]
            )
            for job_id in ids:
                try:
                    process(job_id)
                except Variant.DoesNotExist:
                    continue
                except Exception:
                    logger.exception("Worker could not finish %s", job_id)
            time.sleep(1)
