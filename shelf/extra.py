from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.response import Response
from .api import book_for, owned, checked_chapters, member, visible
from .models import Book, Edition, Shelf, Variant
from .voices import catalog as active_catalog
from .media_api import public
from .jobs import permitted


@api_view(["GET", "POST", "PATCH", "DELETE"])
def chapters(r, pk, op="list"):
    individual = op == "item"
    if individual:
        # JSON chapters retain stable UUIDs across edits and reordering.
        b = next(
            (b for b in visible(r) if any(c["id"] == str(pk) for c in b.chapters)), None
        )
        if not b:
            return Response(status=404)
    else:
        b = book_for(r, pk)
    if r.method == "GET":
        return Response(
            next(c for c in b.chapters if c["id"] == str(pk))
            if individual
            else b.chapters
        )
    owned(r, b)
    if b.status == "hidden":
        raise PermissionDenied()
    with transaction.atomic():
        b = Book.objects.select_for_update().get(pk=b.pk)
        cs = list(b.chapters)
        if op == "reorder":
            order = r.data.get("ids", [])
            by_id = {c["id"]: c for c in cs}
            if len(order) != len(cs) or set(order) != set(by_id):
                raise ValidationError("Provide all chapter ids exactly once")
            cs = [by_id[k] for k in order]
        elif individual:
            if r.method == "DELETE":
                cs = [c for c in cs if c["id"] != str(pk)]
            else:
                cs = [
                    {**c, **r.data, "id": c["id"]} if c["id"] == str(pk) else c
                    for c in cs
                ]
        else:
            cs.append(r.data)
        cs = checked_chapters(cs)
        if not cs and b.status == "published":
            raise ValidationError("Published work requires a chapter")
        b.version += 1
        b.chapters = cs
        b.save()
        Edition.objects.create(
            book=b, number=b.version, chapters=cs, language=b.language
        )
    return Response(cs)


@api_view(["GET"])
def catalog(r, op):
    VOICES, PRESETS = active_catalog()
    if op == "voices":
        return Response([dict(voice_id=k, language=v) for k, v in VOICES.items()])
    if op == "narration-presets":
        return Response(
            [
                dict(name=k, rate=v[0], pitch=v[1], volume=v[2])
                for k, v in PRESETS.items()
            ]
        )
    return Response(
        [
            dict(
                name=n,
                url="/static/amb/" + n + ".mp3",
                license="CC0-1.0",
                source="Original procedural synthesis for Litora",
            )
            for n in "rain storm fire forest sea wind city library space music mystery".split()
        ]
    )


@api_view(["GET", "PUT"])
def progress(r, mode, pk=None):
    u = member(r)
    key = "progress" if mode == "reading" else "listening"
    if not pk:
        return Response(
            list(
                Shelf.objects.filter(user=u, book__in=visible(r))
                .exclude(**{key: {}})
                .values("book_id", key)
            )
        )
    if mode == "reading":
        b = book_for(r, pk)
    else:
        v = get_object_or_404(Variant, pk=pk, status="completed", kind="audio")
        if not permitted(v):
            raise PermissionDenied()
        b = v.edition.book
    row, _ = Shelf.objects.get_or_create(user=u, book=b)
    if r.method == "PUT":
        if not isinstance(r.data, dict) or len(str(r.data)) > 8000:
            raise ValidationError("Invalid position")
        setattr(row, key, r.data)
        row.save(update_fields=[key, "visited"])
    return Response(getattr(row, key))


@api_view(["POST"])
def chapter_upload(r, pk, chapter_id):
    from django.db import transaction
    from .documents import extract
    from .models import Book, Edition, ChapterSource
    b = book_for(r, pk)
    owned(r, b)
    if b.status == "hidden":
        raise PermissionDenied()
    f = r.FILES.get("file")
    if not f or f.size > 50 * 1024 * 1024:
        raise ValidationError("Choose a supported file up to 50 MB")
    try:
        parsed = extract(f)
        parsed = checked_chapters(parsed)
    except Exception as error:
        raise ValidationError(str(error) if isinstance(error, ValueError) else "Cannot read this file")
    if not parsed:
        raise ValidationError("This file contains no readable text")
    content = "".join(piece["html"] for piece in parsed)
    f.seek(0)
    with transaction.atomic():
        b = Book.objects.select_for_update().get(pk=b.pk)
        chapters = list(b.chapters)
        found = next((i for i, c in enumerate(chapters) if c["id"] == str(chapter_id)), None)
        if found is None:
            raise ValidationError("Chapter no longer exists")
        chapters[found] = {**chapters[found], "html": content}
        b.chapters = chapters
        b.version += 1
        b.save()
        Edition.objects.create(book=b, number=b.version, chapters=chapters, language=b.language)
        ChapterSource.objects.create(book=b, chapter_id=chapter_id, file=f, filename=f.name[:240])
    return Response({"chapter": chapters[found], "version": b.version})
