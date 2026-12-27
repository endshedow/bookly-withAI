import os
from pathlib import Path
import re
from django.conf import settings
from django.db import transaction
from django.http import FileResponse, StreamingHttpResponse, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied, Throttled
from .api import book_for, member
from .models import SiteFlag, Variant, Edition, User
from .voices import catalog
from .audio_engine import capabilities, preflight
from .jobs import enqueue, permitted


def translation_key(language):
    return f"{os.getenv('TRANSLATION_PROVIDER', 'google')}-v2/{language}"


def public(j):
    return dict(
        id=j.pk,
        kind=j.kind,
        status=j.status,
        progress=j.progress,
        options=j.options,
        error=j.error,
        version=j.edition.number,
        current_engine=(j.key.startswith(("local-v3/", "edge-v3/")) if j.kind == "audio" else j.kind == "translation" and j.key == translation_key(j.options.get("language"))),
        can_retry=j.status in ("failed", "cancelled") and (j.kind in ("translation", "audio") or j.attempts < 5),
        fallback_used=any(c.get("fallback") for c in j.result) if j.kind == "audio" else False,
        chapters=(
            [{k: v for k, v in c.items() if k != "file"} for c in j.result]
            if j.status == "completed"
            else []
        ),
    )


@api_view(["GET", "POST"])
def variants(r, pk, what, generate=False):
    b = book_for(r, pk)
    VOICES, PRESETS = catalog()
    audio = what in ("audiobooks", "audiobook-options")
    if b.status != "published" or (
        not b.allow_audio if audio else not b.allow_translation
    ):
        raise PermissionDenied()
    ed = get_object_or_404(Edition, book=b, number=b.version)
    jobs = ed.variant_set.filter(
        kind="audio" if audio else "translation"
    ).select_related("edition__book")
    if r.method == "GET":
        return Response(
            {
                "variants": [public(j) for j in jobs if permitted(j)],
                "voices": VOICES,
                "presets": list(PRESETS),
                "audio_capabilities": capabilities(),
            }
        )
    if not generate:
        return Response(status=405)
    u = member(r)
    lang = r.data.get(
        "language", ("en" if b.language == "ru" else "ru") if not audio else b.language
    )
    opts = {"language": lang}
    if audio:
        voice = r.data.get("voice")
        preset = r.data.get("narration_preset", "neutral")
        try:
            preflight(voice or "")
        except ValueError as exc:
            raise ValidationError(str(exc))
        if VOICES.get(voice) != lang or preset not in PRESETS:
            raise ValidationError("Invalid voice or preset")
        tr = None
        if lang != b.language:
            if not b.allow_translation:
                raise PermissionDenied()
            tr = (
                ed.variant_set.filter(
                    kind="translation", status="completed", options__language=lang
                )
                .order_by("-created")
                .first()
            )
            if not tr:
                raise ValidationError("Generate translation first")
        allow_fallback = r.data.get("allow_fallback", True)
        if not isinstance(allow_fallback, bool):
            raise ValidationError("allow_fallback must be boolean")
        if voice.startswith("local-"):
            allow_fallback = True
        opts.update(voice=voice, preset=preset, translation=str(tr.pk) if tr else "", allow_fallback=allow_fallback)
        provider = "local-v3" if voice.startswith("local-") else "edge-v3"
        key = f'{provider}/{lang}/{voice}/{preset}/{opts["translation"]}'
        if not allow_fallback:
            key += "/neural-only"
    else:
        if lang not in ("ru", "en") or lang == b.language:
            raise ValidationError("Choose another language")
        key = translation_key(lang)
    with transaction.atomic():
        SiteFlag.objects.get_or_create(name="generation-quota")
        SiteFlag.objects.select_for_update().get(pk="generation-quota")
        User.objects.select_for_update().get(pk=u.pk)
        j = jobs.filter(key=key).first()
        if not j:
            if (
                Variant.objects.filter(
                    owner=u, status__in=["pending", "processing"]
                ).count()
                >= 2
                or Variant.objects.filter(status__in=["pending", "processing"]).count()
                >= 40
            ):
                raise Throttled()
            j, created = Variant.objects.get_or_create(
                edition=ed,
                key=key,
                defaults=dict(
                    options=opts, owner=u, kind="audio" if audio else "translation"
                ),
            )
            if created:
                enqueue(j)
        return Response(public(j), 200 if j.status == "completed" else 202)


@api_view(["GET", "POST"])
def task(r, pk, op=""):
    j = get_object_or_404(Variant.objects.select_related("edition__book"), pk=pk)
    if not permitted(j) or (j.kind == "document" and r.user != j.owner):
        raise PermissionDenied()
    if r.method == "POST":
        u = member(r)
        if op == "retry":
            with transaction.atomic():
                j = Variant.objects.select_for_update().get(pk=pk)
                if j.status not in ("cancelled", "failed") or (j.kind not in ("translation", "audio") and j.attempts >= 5):
                    raise ValidationError("Retry unavailable")
                if (
                    Variant.objects.filter(
                        owner=u, status__in=["pending", "processing"]
                    ).count()
                    >= 2
                ):
                    raise Throttled()
                if j.kind == "audio":
                    try:
                        preflight(j.options.get("voice", ""))
                    except ValueError as exc:
                        raise ValidationError(str(exc))
                j.status = "pending"
                j.error = ""
                j.owner = u
                j.save()
                enqueue(j)
        elif op == "cancel" and j.owner == u:
            Variant.objects.filter(pk=pk, status__in=["pending", "processing"]).update(
                status="cancelled"
            )
            j.refresh_from_db()
        else:
            raise PermissionDenied()
    return Response(public(j))


@api_view(["GET"])
def listen(r, pk, index):
    j = get_object_or_404(
        Variant.objects.select_related("edition__book"),
        pk=pk,
        kind="audio",
        status="completed",
    )
    if not permitted(j) or (
        r.GET.get("download") and not j.edition.book.allow_download
    ):
        raise PermissionDenied()
    if index >= len(j.result):
        return Response(status=404)
    path = settings.MEDIA_ROOT / "variants" / str(j.pk) / j.result[index]["file"]
    if not path.is_file():
        return Response(status=404)
    size = path.stat().st_size
    header = r.headers.get("Range")
    if header:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
        if not match or not any(match.groups()):
            return HttpResponse(
                status=416, headers={"Content-Range": f"bytes */{size}"}
            )
        left, right = match.groups()
        start = int(left) if left else max(0, size - int(right))
        end = min(size - 1, int(right)) if left and right else size - 1
        if start > end:
            return HttpResponse(
                status=416, headers={"Content-Range": f"bytes */{size}"}
            )

        def stream():
            with path.open("rb") as f:
                f.seek(start)
                remaining = end - start + 1
                while remaining:
                    chunk = f.read(min(remaining, 65536))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        res = StreamingHttpResponse(stream(), status=206, content_type="audio/mpeg")
        res["Content-Range"] = f"bytes {start}-{end}/{size}"
        res["Content-Length"] = end - start + 1
    else:
        res = FileResponse(
            path.open("rb"),
            content_type="audio/mpeg",
            as_attachment=bool(r.GET.get("download")),
            filename=f"chapter-{index+1}.mp3",
        )
    res["Accept-Ranges"] = "bytes"
    res["Cache-Control"] = "private, no-store"
    return res


@api_view(["GET"])
def cover(r, pk):
    b = book_for(r, pk)
    file = b.cover.partition("?v=")[2]
    if not re.fullmatch(r"[a-f0-9-]{36}\.(?:jpg|png)", file):
        return Response(status=404)
    return FileResponse(
        (settings.MEDIA_ROOT / "covers" / file).open("rb"),
        content_type="image/png" if file.endswith(".png") else "image/jpeg",
    )
