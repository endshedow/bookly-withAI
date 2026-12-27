from celery import shared_task


@shared_task(acks_late=True, reject_on_worker_lost=True)
def generate(job_id):
    from .jobs import process

    process(job_id)


@shared_task
def recover_pending():
    from django.utils import timezone
    from datetime import timedelta
    from .models import Variant

    jobs = Variant.objects.filter(
        status__in=["pending", "processing"],
        touched__lt=timezone.now() - timedelta(minutes=10),
    )
    for pk, kind in jobs.values_list("pk", "kind")[:100]:
        generate.apply_async(
            args=[str(pk)], queue="tts" if kind == "audio" else "translation"
        )
