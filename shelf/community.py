from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .api import member, visible, card, state, profile, required
from .models import User, Follow, Shelf, Notice, Book, Collection, Comment, Variant


@api_view(["GET", "POST", "DELETE", "PATCH"])
def community(r, op, pk=None):
    if op in ("authors", "follow"):
        a = get_object_or_404(User, pk=pk, is_author=True)
        if op == "follow":
            u = member(r)
            if u == a:
                raise PermissionDenied()
            if r.method == "POST":
                _, created = Follow.objects.get_or_create(author=a, user=u)
                if created:
                    Notice.objects.create(user=a, message=u.username + " · Follow")
            elif r.method == "DELETE":
                Follow.objects.filter(author=a, user=u).delete()
        return Response(
            {
                **profile(a),
                "books": [
                    card(b) for b in Book.objects.filter(author=a, status="published")
                ],
                "following": r.user.is_authenticated
                and Follow.objects.filter(user=r.user, author=a).exists(),
            }
        )
    if op == "collections" and r.method == "GET" and pk:
        c = get_object_or_404(Collection, pk=pk)
        if not c.public and c.user != r.user:
            raise PermissionDenied()
        return Response(
            {
                "name": c.name,
                "results": [card(b) for b in c.books.filter(pk__in=visible(r))],
            }
        )
    u = member(r)
    if op in ("library", "history"):
        rows = (
            Shelf.objects.filter(user=u, book__in=visible(r))
            .select_related("book__author")
            .order_by("-visited")
        )
        if op == "history" and r.method == "DELETE":
            rows.update(progress={}, listening={})
            return Response({})
        if op == "history":
            rows = rows.exclude(progress={}, listening={})
        return Response([{**card(row.book), "state": state(row)} for row in rows])
    if op == "notifications":
        if r.method == "POST":
            Notice.objects.filter(user=u).update(read=True)
        return Response(
            list(
                Notice.objects.filter(user=u)
                .order_by("-created")
                .values("id", "message", "book_id", "read")[:100]
            )
        )
    if op == "collections":
        if r.method == "POST" and not pk:
            c = Collection.objects.create(
                user=u,
                name=required(r.data.get("name"), 100),
                public=r.data.get("public") is True,
            )
            return Response({"id": c.pk}, 201)
        if pk:
            c = get_object_or_404(Collection, user=u, pk=pk)
            if r.method == "DELETE":
                c.delete()
            elif r.method == "PATCH":
                c.name = required(r.data.get("name", c.name), 100)
                c.public = r.data.get("public", c.public) is True
                c.save()
                if "books" in r.data:
                    c.books.set(visible(r).filter(pk__in=r.data["books"]))
            return Response({})
        return Response(
            list(Collection.objects.filter(user=u).values("id", "name", "public"))
        )
    if op == "comments" and pk:
        c = get_object_or_404(Comment, pk=pk)
        if c.user != u and not u.is_staff:
            raise PermissionDenied()
        if r.method == "DELETE":
            c.delete()
        elif r.method == "PATCH":
            c.body = required(r.data.get("body"), 4000)
            c.save()
        return Response({})
    if op == "dashboard":
        works = Book.objects.filter(author=u).order_by("-updated")
        audience = Shelf.objects.filter(book__author=u)
        from django.utils import timezone
        from django.db.models.functions import TruncDate
        from datetime import timedelta
        from .models import Event

        series = list(
            Event.objects.filter(
                book__author=u, created__gte=timezone.now() - timedelta(days=30)
            )
            .annotate(day=TruncDate("created"))
            .values("day", "kind")
            .annotate(total=Count("id"))
            .order_by("day")
        )
        return Response(
            dict(
                timeline=series,
                downloads=sum(x["total"] for x in series if x["kind"] == "download"),
                listening=audience.exclude(listening={}).count(),
                finished=audience.filter(shelf="finished").count(),
                works=[card(b) for b in works],
                views=works.aggregate(n=Sum("views"))["n"] or 0,
                readers=audience.values("user").distinct().count(),
                followers=u.followers.count(),
                likes=audience.filter(liked=True).count(),
                tasks=list(
                    Variant.objects.filter(edition__book__author=u).values(
                        "kind", "status", "progress"
                    )[:100]
                ),
            )
        )
    return Response(status=404)
