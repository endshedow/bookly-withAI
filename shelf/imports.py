import os
import re
import subprocess
import tempfile
from pathlib import Path
from django.db import transaction
from .documents import extract, plain, split_text
from .models import Book, Edition, Notice


def recognize(source, folder):
    from shutil import which

    if not all(which(cmd) for cmd in ["pdfinfo", "pdftoppm", "tesseract"]):
        raise ValueError("OCR requires Poppler and Tesseract with rus and eng")
    meta = subprocess.check_output(["pdfinfo", str(source)], timeout=20, text=True)
    pages = int(re.search(r"^Pages:\s+(\d+)", meta, re.M)[1])
    if not 1 <= pages <= 80:
        raise ValueError("OCR limit: 80 pages per document")
    texts = []
    for page in range(1, pages + 1):
        cache = folder / f"ocr-{page}.txt"
        if not cache.exists():
            image = folder / "ocrpage"
            subprocess.run(
                [
                    "pdftoppm",
                    "-scale-to",
                    "2200",
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    "-singlefile",
                    "-png",
                    str(source),
                    str(image),
                ],
                check=True,
                timeout=30,
                capture_output=True,
            )
            text = subprocess.check_output(
                ["tesseract", str(image) + ".png", "stdout", "-l", "rus+eng"],
                timeout=90,
                stderr=subprocess.DEVNULL,
            )
            cache.write_bytes(text)
        texts.append(cache.read_text())
    return split_text("\n".join(texts))


def import_work(job, folder):
    from .api import checked_chapters

    b = job.edition.book
    if b.version != job.edition.number or b.original.name != job.options["file"]:
        raise PermissionError()
    f = b.original
    if job.options.get("ocr"):
        chapters = recognize(f.path, folder)
    else:
        with f.open("rb"):
            chapters = extract(f)
    chapters = checked_chapters(chapters)
    if not chapters:
        raise ValueError("No readable text. For scanned PDFs choose OCR.")
    letters = plain(chapters[0]["html"])[:3000]
    lang = (
        "ru"
        if len(re.findall("[а-яё]", letters, re.I))
        > len(re.findall("[a-z]", letters, re.I))
        else "en"
    )
    with transaction.atomic():
        b = Book.objects.select_for_update().get(pk=b.pk)
        job.refresh_from_db()
        if (
            b.version != job.edition.number
            or job.status == "cancelled"
            or b.original.name != job.options["file"]
        ):
            raise PermissionError()
        b.chapters = chapters
        b.language = lang
        b.status = "draft"
        b.version += 1
        b.save()
        Edition.objects.create(
            book=b, number=b.version, chapters=chapters, language=lang
        )
        job.status = "completed"
        job.progress = 100
        job.save(update_fields=["status", "progress", "touched"])
        Notice.objects.create(
            user=job.owner, book=b, message="Import · " + b.title[:180]
        )
