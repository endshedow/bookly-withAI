import shutil
import subprocess
import tempfile
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.response import Response
from .api import member, owned, checked_chapters
from .models import Variant
from .jobs import permitted, render_audio
from .voices import catalog
from .media_api import public


@api_view(["POST"])
def preview(r):
    member(r)
    voices, presets = catalog()
    voice = r.data.get("voice")
    preset = r.data.get("narration_preset", "neutral")
    if voice not in voices or preset not in presets:
        raise ValidationError("Unknown voice or style")
    allow_fallback = r.data.get("allow_fallback", True)
    if not isinstance(allow_fallback, bool):
        raise ValidationError("allow_fallback must be boolean")
    folder = settings.MEDIA_ROOT / "previews" / voice / preset
    if not allow_fallback:
        folder /= "neural-only"
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / "preview.mp3"
    if not final.exists():
        with tempfile.TemporaryDirectory(dir=folder) as d:
            text = (
                "Добро пожаловать в Литору."
                if voices[voice] == "ru"
                else "Welcome to the Litora reading room."
            )
            try:
                result = render_audio(
                    text, {"voice": voice, "preset": preset, "allow_fallback": allow_fallback}, Path(d), 0
                )
                (Path(d) / result["file"]).replace(final)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=503)
            except Exception:
                return Response({"detail": "Voice preview unavailable. Check FFmpeg and espeak-ng."}, status=503)
    return FileResponse(final.open("rb"), content_type="audio/mpeg")


@api_view(["GET", "POST"])
def derivative(r, pk, op, kind):
    j = get_object_or_404(
        Variant.objects.select_related("edition__book"),
        pk=pk,
        kind=kind,
        status="completed",
    )
    if not permitted(j):
        raise PermissionDenied()
    if op == "chapters":
        return Response(public(j)["chapters"])
    if op == "revise":
        owned(r, j.edition.book)
        result = checked_chapters(r.data.get("chapters"))
        if [c["id"] for c in result] != [c["id"] for c in j.result]:
            raise ValidationError("Chapter identifiers must match")
        import hashlib, json

        key = (
            "editorial/"
            + j.options["language"]
            + "/"
            + hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        )
        revised, _ = Variant.objects.get_or_create(
            edition=j.edition,
            key=key,
            defaults=dict(
                owner=r.user,
                kind="translation",
                status="completed",
                progress=100,
                options={**j.options, "editorial": True},
                result=result,
            ),
        )
        return Response(public(revised))
    if not j.edition.book.allow_download:
        raise PermissionDenied()
    folder = settings.MEDIA_ROOT / "variants" / str(j.pk)
    final = folder / "book.mp3"
    if not final.exists():
        if len(j.result) == 1:
            return FileResponse(
                (folder / j.result[0]["file"]).open("rb"),
                as_attachment=True,
                filename="book.mp3",
            )
        with tempfile.TemporaryDirectory(dir=folder) as d:
            manifest = Path(d) / "chapters.txt"
            manifest.write_text(
                "".join(
                    "file '"
                    + str((folder / c["file"]).resolve()).replace("'", "'\\''")
                    + "'\n"
                    for c in j.result
                )
            )
            try:
                out = Path(d) / "book.mp3"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-nostdin",
                        "-f",
                        "concat",
                        "-safe",
                        "0",
                        "-i",
                        str(manifest),
                        "-c",
                        "copy",
                        str(out),
                    ],
                    timeout=180,
                    check=True,
                )
                out.replace(final)
            except (OSError, subprocess.SubprocessError):
                return Response({"detail": "FFmpeg export unavailable"}, status=503)
    return FileResponse(
        final.open("rb"),
        as_attachment=True,
        filename="book.mp3",
        content_type="audio/mpeg",
    )
