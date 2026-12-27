import json
import uuid
from pathlib import Path
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.core.validators import validate_email, URLValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, Count, Avg, F, Exists, OuterRef
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from rest_framework.decorators import api_view
from rest_framework.exceptions import (
    ValidationError,
    NotAuthenticated,
    PermissionDenied,
    Throttled,
)
from rest_framework.response import Response
from .models import (
    Event,
    User,
    Book,
    Edition,
    Variant,
    Shelf,
    Comment,
    Follow,
    Notice,
    Report,
    Collection,
)
from .documents import clean, plain, extract
from .voices import VOICES, PRESETS
from .jobs import enqueue, permitted
from .atmosphere import detect
from .security import require_csrf, attach_tokens, revoke, renew, email_token


def member(r):
    if not r.user.is_authenticated:
        raise NotAuthenticated()
    return r.user


def visible(r):
    return Book.objects.filter(
        Q(status="published")
        | (Q(author=r.user) if r.user.is_authenticated else Q(pk__isnull=True))
    )


def book_for(r, pk):
    return get_object_or_404(visible(r), pk=pk)


def owned(r, b):
    if member(r) != b.author:
        raise PermissionDenied()


def profile(u, private=False):
    d = dict(
        id=u.pk,
        username=u.username,
        bio=u.bio,
        is_author=u.is_author,
        followers=u.followers.count(),
    )
    if private:
        from .reader_stats import profile_stats

        d.update(
            stats=profile_stats(u),
            date_joined=u.date_joined,
            email=u.email,
            preferences=u.preferences,
            verified=u.verified,
            is_staff=u.is_staff,
        )
    return d


def card(b):
    stats = Shelf.objects.filter(book=b).aggregate(
        rating=Avg("rating", filter=Q(rating__gt=0)),
        likes=Count("pk", filter=Q(liked=True)),
    )
    return {
        **{
            k: getattr(b, k)
            for k in (
                "id",
                "title",
                "description",
                "kind",
                "genre",
                "tags",
                "cover",
                "status",
                "language",
                "level",
                "source",
                "version",
                "views",
                "allow_audio",
                "allow_translation",
                "allow_download",
            )
        },
        "author": b.author.username,
        "author_id": b.author_id,
        "chapter_count": len(b.chapters),
        **stats,
    }


def state(row):
    return {
        k: getattr(row, k)
        for k in (
            "liked",
            "favorite",
            "rating",
            "shelf",
            "progress",
            "listening",
            "marks",
            "hidden",
        )
    }


def detail(r, b):
    row = (
        Shelf.objects.filter(user=r.user, book=b).first()
        if r.user.is_authenticated
        else None
    )
    return {
        **card(b),
        "chapters": [{**c, "atmosphere": detect(c)} for c in b.chapters],
        "state": state(row) if row else {},
        "following": r.user.is_authenticated
        and Follow.objects.filter(user=r.user, author=b.author).exists(),
    }


def required(value, length=180):
    if not isinstance(value, str) or not value.strip() or len(value) > length:
        raise ValidationError("Invalid or empty field")
    return value.strip()


def checked_chapters(raw):
    if (
        not isinstance(raw, list)
        or len(raw) > 1000
        or len(json.dumps(raw, ensure_ascii=False)) > 3_000_000
    ):
        raise ValidationError("Invalid chapters or text too long")
    result = []
    ids = set()
    for c in raw:
        if not isinstance(c, dict) or not isinstance(c.get("html", ""), str):
            raise ValidationError("Invalid chapter")
        try:
            key = str(uuid.UUID(str(c.get("id"))))
        except ValueError:
            key = str(uuid.uuid4())
        if key in ids:
            raise ValidationError("Duplicate chapter")
        ids.add(key)
        result.append(
            dict(id=key, title=required(c.get("title")), html=clean(c["html"]))
        )
    return result


@csrf_protect
@api_view(["GET", "POST", "PATCH"])
def auth(r, op):
    if r.method != "GET":
        require_csrf(r)
    if op == "refresh" and r.method == "POST":
        return renew(r)
    if op == "me" and r.method == "GET":
        from django.middleware.csrf import get_token

        get_token(r._request)
        return Response(profile(r.user, True) if r.user.is_authenticated else None)
    if op == "me" and r.method == "PATCH":
        u = member(r)
        for k in ("preferences", "bio", "is_author"):
            if k in r.data:
                v = r.data[k]
                if (
                    (k == "preferences" and not isinstance(v, dict))
                    or (k == "is_author" and not isinstance(v, bool))
                    or (k == "bio" and (not isinstance(v, str) or len(v) > 3000))
                ):
                    raise ValidationError(k)
                setattr(u, k, v)
        u.save()
        return Response(profile(u, True))
    if r.method != "POST":
        return Response(status=405)
    if op == "register":
        name = required(r.data.get("username"), 80)
        email = required(r.data.get("email")).lower()
        try:
            validate_email(email)
            User.username_validator(name)
        except DjangoValidationError:
            raise ValidationError("Invalid username or email")
        password = required(r.data.get("password"), 256)
        if len(password) < 8 or User.objects.filter(email__iexact=email).exists():
            raise ValidationError(
                "Use a unique email and at least 8 password characters"
            )
        try:
            u = User.objects.create_user(username=name, email=email, password=password)
        except IntegrityError:
            raise ValidationError("Username already taken")
        login(r, u)
        return attach_tokens(Response(profile(u, True), 201), u)
    if op == "login":
        u = authenticate(
            r, username=r.data.get("username"), password=r.data.get("password")
        )
        if u is None:
            raise ValidationError("Invalid credentials")
        login(r, u)
        return attach_tokens(Response(profile(u, True)), u)
    if op == "logout":
        logout(r)
        return revoke(r, Response({}))
    if op in ("password-reset", "verify-email"):
        u = (
            member(r)
            if op == "verify-email"
            else User.objects.filter(email__iexact=r.data.get("email", "")).first()
        )
        if u and u.email:
            action = "confirm" if op == "verify-email" else "reset"
            token = (
                email_token if action == "confirm" else default_token_generator
            ).make_token(u)
            link = (
                r.build_absolute_uri("/")
                + "#/"
                + action
                + "/"
                + str(u.pk)
                + "/"
                + token
            )
            send_mail(
                "Litora · " + action, link, settings.DEFAULT_FROM_EMAIL, [u.email]
            )
        return Response({"sent": True})
    if op in ("reset", "confirm"):
        u = get_object_or_404(User, pk=r.data.get("uid"))
        if not (
            email_token if op == "confirm" else default_token_generator
        ).check_token(u, r.data.get("token", "")):
            raise ValidationError("Expired link")
        if op == "reset":
            pwd = required(r.data.get("password"), 256)
            if len(pwd) < 8:
                raise ValidationError("Minimum 8 characters")
            u.set_password(pwd)
        else:
            u.verified = True
        u.save()
        return Response({})
    return Response(status=404)


@api_view(["GET", "POST", "PATCH", "DELETE"])
def books(r, kind="book", pk=None):
    if r.method == "GET":
        if pk:
            b = book_for(r, pk)
            return Response(detail(r, b))
        qs = visible(r).select_related("author").order_by("-created")
        if r.query_params.get("mine") == "1":
            qs = qs.filter(author=member(r))
        else:
            qs = qs.filter(status="published")
        if kind != "all":
            qs = qs.filter(kind=kind)
        q = r.query_params.get("q", "")
        if q:
            from django.db import connection

            if connection.vendor == "sqlite":
                from django.db.models import Func

                connection.ensure_connection()
                connection.connection.create_function(
                    "litora_casefold",
                    1,
                    lambda v: (v or "").casefold(),
                    deterministic=True,
                )
                qs = qs.alias(
                    **{
                        "fold_" + k: Func(F(col), function="litora_casefold")
                        for k, col in [
                            ("title", "title"),
                            ("author", "author__username"),
                            ("genre", "genre"),
                            ("desc", "description"),
                        ]
                    }
                )
                q = q.casefold()
                qs = qs.filter(
                    Q(fold_title__contains=q)
                    | Q(fold_author__contains=q)
                    | Q(fold_genre__contains=q)
                    | Q(fold_desc__contains=q)
                )
            else:
                qs = qs.filter(
                    Q(title__icontains=q)
                    | Q(author__username__icontains=q)
                    | Q(genre__icontains=q)
                    | Q(description__icontains=q)
                )
        for k in ("genre", "language", "level", "author_id"):
            if r.query_params.get(k):
                qs = qs.filter(**{k: r.query_params[k]})
        tab = r.query_params.get("tab", "")
        if tab == "popular":
            qs = qs.order_by("-views", "-created")
        if tab == "following":
            qs = qs.filter(author__followers__user=member(r))
        if tab == "education":
            qs = qs.filter(kind="education")
        if tab == "audio":
            completed = Variant.objects.filter(
                edition__book_id=OuterRef("pk"), edition__number=OuterRef("version"),
                kind="audio", status="completed",
            ).filter(Q(edition__book__allow_translation=True) | Q(options__translation="")
                     | Q(options__translation=None) | ~Q(options__has_key="translation"))
            qs = qs.filter(allow_audio=True).filter(Exists(completed))
        if r.user.is_authenticated:
            qs = qs.exclude(shelf__user=r.user, shelf__hidden=True)
            if tab == "personal" and r.user.preferences.get("personal", True):
                from .recommendations import personal_order

                qs = personal_order(qs, r.user)
        try:
            page = max(0, int(r.query_params.get("offset", 0)))
        except ValueError:
            raise ValidationError("Invalid offset")
        rows = list(qs[page : page + 25])
        return Response(
            {
                "results": [card(b) for b in rows[:24]],
                "next": page + 24 if len(rows) > 24 else None,
            }
        )
    u = member(r)
    with transaction.atomic():
        b = (
            get_object_or_404(Book.objects.select_for_update(), pk=pk)
            if pk
            else Book(author=u, kind=kind)
        )
        owned(r, b)
        if r.method == "DELETE":
            b.delete()
            return Response(status=204)
        if not u.is_author:
            raise PermissionDenied("Activate author profile")
        if b.status == "hidden" and not u.is_staff:
            raise PermissionDenied("Under moderation")
        old = (b.chapters, b.language)
        for k, limit in [
            ("title", 180),
            ("description", 5000),
            ("genre", 80),
            ("tags", 200),
            ("level", 20),
        ]:
            if k in r.data:
                v = r.data[k]
                if not isinstance(v, str) or len(v) > limit:
                    raise ValidationError(k)
                setattr(b, k, v)
        required(b.title)
        if "source" in r.data and r.data["source"]:
            try:
                URLValidator(schemes=["https", "http"])(r.data["source"])
            except DjangoValidationError:
                raise ValidationError("Invalid source URL")
            b.source = r.data["source"]
        for k in ("allow_audio", "allow_translation", "allow_download"):
            if k in r.data:
                if not isinstance(r.data[k], bool):
                    raise ValidationError(k)
                setattr(b, k, r.data[k])
        if "language" in r.data:
            if r.data["language"] not in ("ru", "en"):
                raise ValidationError("language")
            b.language = r.data["language"]
        if "chapters" in r.data:
            b.chapters = checked_chapters(r.data["chapters"])
        if b.status == "published" and not any(plain(c["html"]) for c in b.chapters):
            raise ValidationError("Published work requires text")
        if pk and old != (b.chapters, b.language):
            b.version += 1
        b.save()
        Edition.objects.get_or_create(
            book=b,
            number=b.version,
            defaults={"chapters": b.chapters, "language": b.language},
        )
        return Response(detail(r, b), 200 if pk else 201)


@api_view(["POST", "PUT", "DELETE", "GET"])
def action(r, pk, op):
    b = book_for(r, pk)
    if op == "download" and r.method == "GET":
        if not b.allow_download:
            raise PermissionDenied()
        Event.objects.create(book=b, kind="download")
        if b.original:
            return FileResponse(b.original.open("rb"), as_attachment=True)
        response = HttpResponse(
            "\n\n".join(c["title"] + "\n" + plain(c["html"]) for c in b.chapters),
            content_type="text/plain; charset=utf-8",
        )
        response["Content-Disposition"] = 'attachment; filename="book.txt"'
        return response
    if op == "reviews" and r.method == "GET":
        return Response(
            [
                dict(
                    id=c.pk,
                    author=c.user.username,
                    user_id=c.user_id,
                    body=c.body,
                    parent=c.parent_id,
                    created=c.created.isoformat(),
                )
                for c in b.comment_set.select_related("user").order_by("created")[:500]
            ]
        )
    if op == "visit" and r.method == "POST":
        Book.objects.filter(pk=pk).update(views=F("views") + 1)
        Event.objects.create(book=b, kind="visit")
        if r.user.is_authenticated:
            Shelf.objects.get_or_create(user=r.user, book=b)
        return Response({})
    u = member(r)
    if r.method == "GET":
        return Response(status=405)
    if op in ("publish", "unpublish", "upload", "cover"):
        owned(r, b)
        if b.status == "hidden" and not u.is_staff:
            raise PermissionDenied()
        if op == "cover":
            from .pictures import save_cover

            try:
                name = save_cover(r.FILES.get("file"))
            except Exception:
                raise ValidationError("Invalid cover, maximum 5 MB")
            b.cover = "/api/v1/covers/" + str(b.pk) + "/?v=" + name
            b.save(update_fields=["cover"])
        elif op == "upload":
            f = r.FILES.get("file")
            if not f:
                raise ValidationError("Missing file")
            if r.query_params.get("async") == "1":
                if f.size > 50 * 1024**2:
                    raise ValidationError("Limit: 50 MB")
                if r.query_params.get("ocr") == "1" and not f.name.lower().endswith(
                    ".pdf"
                ):
                    raise ValidationError("OCR requires a PDF")
                with transaction.atomic():
                    b = Book.objects.select_for_update().get(pk=b.pk)
                    if (
                        Variant.objects.filter(
                            owner=u, status__in=["pending", "processing"]
                        ).count()
                        >= 2
                    ):
                        raise Throttled()
                    b.original = f
                    b.status = "draft"
                    b.version += 1
                    b.save()
                    ed = Edition.objects.create(
                        book=b,
                        number=b.version,
                        chapters=b.chapters,
                        language=b.language,
                    )
                    job = Variant.objects.create(
                        edition=ed,
                        owner=u,
                        key="document",
                        kind="document",
                        options={
                            "file": b.original.name,
                            "ocr": r.query_params.get("ocr") == "1",
                        },
                    )
                    enqueue(job)
                return Response(
                    {"id": job.pk, "book_id": b.pk, "status": job.status}, 202
                )
            try:
                chapters = checked_chapters(extract(f))
                if not chapters:
                    raise ValueError("No readable text")
            except Exception as e:
                raise ValidationError(
                    str(e) if isinstance(e, ValueError) else "Cannot read this document"
                )
            f.seek(0)
            with transaction.atomic():
                b = Book.objects.select_for_update().get(pk=b.pk)
                b.chapters = chapters
                b.original = f
                b.version += 1
                b.status = "draft"
                b.save()
                Edition.objects.create(
                    book=b, number=b.version, language=b.language, chapters=chapters
                )
        else:
            if op == "publish" and (
                not any(plain(c["html"]) for c in b.chapters)
                or (b.kind == "fact" and not b.source)
            ):
                raise ValidationError("Text and a source for facts are required")
            b.status = (
                ("processing" if b.kind == "fact" and not u.is_staff else "published")
                if op == "publish"
                else "draft"
            )
            b.save(update_fields=["status"])
            if b.status == "published":
                Notice.objects.bulk_create(
                    [
                        Notice(user_id=id, book=b, message=b.title)
                        for id in u.followers.values_list("user_id", flat=True)
                    ]
                )
        return Response(detail(r, b))
    if op == "reviews":
        parent = (
            get_object_or_404(Comment, book=b, pk=r.data["parent"])
            if r.data.get("parent")
            else None
        )
        c = Comment.objects.create(
            user=u, book=b, body=required(r.data.get("body"), 4000), parent=parent
        )
        if u != b.author:
            Notice.objects.create(
                user=b.author, book=b, message=u.username + " · " + b.title[:160]
            )
        return Response({"id": c.pk}, 201)
    if op == "report":
        Report.objects.create(
            book=b, user=u, reason=required(r.data.get("reason"), 2000)
        )
        return Response({}, 201)
    if op not in ("state", "like", "rating"):
        return Response(status=404)
    with transaction.atomic():
        row, _ = Shelf.objects.select_for_update().get_or_create(book=b, user=u)
        fields = (
            r.data
            if op == "state"
            else (
                {"liked": r.method != "DELETE"}
                if op == "like"
                else {"rating": r.data.get("rating", 0)}
            )
        )
        for k, v in fields.items():
            if (
                k in ("liked", "hidden", "favorite")
                and isinstance(v, bool)
                or k == "rating"
                and type(v) == int
                and 0 <= v <= 5
                or k == "shelf"
                and isinstance(v, str)
                and len(v) <= 60
                or k in ("progress", "listening")
                and isinstance(v, dict)
                and len(json.dumps(v)) < 8000
                or k == "marks"
                and isinstance(v, list)
                and len(json.dumps(v)) < 100000
            ):
                setattr(row, k, v)
            else:
                raise ValidationError(k)
        if row.shelf == "finished" and b.kind == "book":
            row.completed_once = True
        row.save()
        return Response(state(row))
