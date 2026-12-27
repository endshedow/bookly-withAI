from django.core.management.base import BaseCommand
from shelf.audio_engine import capabilities
from shelf.models import Variant


class Command(BaseCommand):
    help = "Check audio tools and queue without sending any book text online"

    def add_arguments(self, parser):
        parser.add_argument("--latest", action="store_true", help="Show voice/language metadata for the latest three audio jobs")

    def handle(self, *args, **kwargs):
        for name, available in capabilities().items():
            self.stdout.write(f"{name}: {'OK' if available else 'MISSING'}")
        self.stdout.write(f"Queued: {Variant.objects.filter(kind='audio', status='pending').count()}")
        self.stdout.write(f"Processing: {Variant.objects.filter(kind='audio', status='processing').count()}")
        if kwargs.get("latest"):
            jobs = Variant.objects.filter(kind="audio").select_related("edition").order_by("-touched")[:3]
            for job in jobs:
                actual = sorted({voice for chapter in job.result for voice in chapter.get("voices_used", [])})
                fallback = any(chapter.get("fallback", False) for chapter in job.result)
                self.stdout.write(f"Task: {job.pk} | {job.status}")
                self.stdout.write(f"Source language: {job.edition.language} | Audio language: {job.options.get('language', 'unknown')} | Translated: {bool(job.options.get('translation'))}")
                self.stdout.write(f"Requested: {job.options.get('voice', 'unknown')} | Actual: {', '.join(actual) or 'not recorded'} | Fallback: {fallback}")
        self.stdout.write("Kali/Debian: sudo apt install ffmpeg espeak-ng")
        self.stdout.write("Start server AND worker: python3 run.py")
        self.stdout.write("For manage.py runserver, start a separate terminal: python3 run.py work")
