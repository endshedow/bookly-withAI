import uuid
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from .api import member, book_for, visible, required, card
from .models import Shelf, Report


@api_view(["GET", "POST", "PATCH", "DELETE"])
def library_items(r, op, pk=None):
    u = member(r)
    rows = Shelf.objects.filter(user=u, book__in=visible(r)).select_related(
        "book__author"
    )
    if op == "favorites":
        if r.method == "GET":
            return Response([card(row.book) for row in rows.filter(favorite=True)])
        b = book_for(r, pk or r.data.get("book_id"))
        row, _ = Shelf.objects.get_or_create(user=u, book=b)
        row.favorite = r.method != "DELETE"
        row.save(update_fields=["favorite"])
        return Response({"favorite": row.favorite})
    if op == "reports":
        b = book_for(r, r.data.get("book_id"))
        report = Report.objects.create(
            user=u, book=b, reason=required(r.data.get("reason"), 2000)
        )
        return Response({"id": report.pk}, 201)
    if op == "preferences":
        if r.method == "PATCH":
            if len(str(r.data)) > 8000:
                raise ValidationError("Settings too large")
            u.preferences.update(r.data)
            u.save(update_fields=["preferences"])
        return Response(u.preferences)
    if r.method == "GET":
        return Response(
            [
                {**mark, "book_id": row.book_id}
                for row in rows
                for mark in row.marks
                if isinstance(mark, dict) and (op != "notes" or mark.get("text"))
            ]
        )
    with transaction.atomic():
        if pk:
            for item in rows.select_for_update():
                target = next(
                    (
                        m
                        for m in item.marks
                        if isinstance(m, dict) and m.get("id") == str(pk)
                    ),
                    None,
                )
                if target:
                    if r.method == "DELETE":
                        item.marks.remove(target)
                    else:
                        target["text"] = required(r.data.get("text"), 4000)
                    item.save(update_fields=["marks"])
                    return Response({})
            return Response(status=404)
        b = book_for(r, r.data.get("book_id"))
        row, _ = Shelf.objects.select_for_update().get_or_create(user=u, book=b)
        key = r.data.get("chapter")
        c = next((ch for ch in b.chapters if ch["id"] == key), None)
        if not c or len(row.marks) >= 500:
            raise ValidationError("Invalid chapter or bookmark limit reached")
        m = {
            "id": str(uuid.uuid4()),
            "chapter": key,
            "title": c["title"],
            "text": str(r.data.get("text", ""))[:4000],
            "quote": str(r.data.get("quote", ""))[:1000],
            "version": b.version,
        }
        row.marks.append(m)
        row.save(update_fields=["marks"])
        return Response(m, 201)
