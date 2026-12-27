from pathlib import Path
from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.urls import path, include
from django.views.decorators.csrf import ensure_csrf_cookie
from shelf import api, community, media_api, extra, derivatives, library_api, fact_feed, games
from shelf.models import User
from rest_framework.decorators import api_view
from rest_framework.response import Response


@ensure_csrf_cookie
def index(r):
    return HttpResponse((settings.BASE_DIR / "static/app/index.html").read_text())


def health(r):
    from django.db import connection, DatabaseError
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


routes = []
schema_paths = {}


def register(route, view, methods, **kwargs):
    import re
    from functools import wraps
    from django.http import HttpResponseNotAllowed

    allowed = methods.split()

    @wraps(view)
    def guarded(request, *args, **kw):
        if request.method not in [*allowed, "OPTIONS", "HEAD"]:
            return HttpResponseNotAllowed(allowed)
        return view(request, *args, **kw)

    routes.append(path(route, guarded, kwargs))
    url = "/api/v1/" + re.sub(r"<(?:uuid|int|str):(\w+)>", r"{\1}", route)
    schema_paths[url] = {
        m.lower(): {
            "summary": m + " " + route,
            "parameters": [
                {
                    "in": "path",
                    "name": p,
                    "required": True,
                    "schema": {"type": "string"},
                }
                for p in re.findall(r"{(\w+)}", url)
            ],
            "responses": {"200": {"description": "Success"}},
        }
        for m in methods.split()
    }


for name in (
    "register",
    "login",
    "logout",
    "refresh",
    "me",
    "password-reset",
    "verify-email",
    "confirm",
    "reset",
):
    register(
        "auth/" + name + "/", api.auth, "GET PATCH" if name == "me" else "POST", op=name
    )
for route, kind in [
    ("books", "book"),
    ("articles", "article"),
    ("education", "education"),
    ("facts", "fact"),
]:
    register(route + "/", api.books, "GET POST", kind=kind)
    register(route + "/<uuid:pk>/", api.books, "GET PATCH DELETE", kind=kind)
    for op in ("publish", "unpublish"):
        register(route + "/<uuid:pk>/" + op + "/", api.action, "POST", op=op)
for op, methods in [
    ("upload", "POST"),
    ("cover", "POST"),
    ("download", "GET"),
    ("state", "PUT"),
    ("like", "POST DELETE"),
    ("rating", "POST"),
    ("reviews", "GET POST"),
    ("report", "POST"),
    ("visit", "POST"),
]:
    register("books/<uuid:pk>/" + op + "/", api.action, methods, op=op)
for route in ("feed", "search", "recommendations"):
    register(route + "/", api.books, "GET", kind="all")
register("books/<uuid:pk>/chapters/", extra.chapters, "GET POST")
register("books/<uuid:pk>/chapters/reorder/", extra.chapters, "POST", op="reorder")
register("books/<uuid:pk>/chapters/<uuid:chapter_id>/upload/", extra.chapter_upload, "POST")
register("chapters/<uuid:pk>/", extra.chapters, "GET PATCH DELETE", op="item")
for name in ("audiobooks", "translations", "audiobook-options"):
    register("books/<uuid:pk>/" + name + "/", media_api.variants, "GET", what=name)
    if name != "audiobook-options":
        register(
            "books/<uuid:pk>/" + name + "/generate/",
            media_api.variants,
            "POST",
            what=name,
            generate=True,
        )
register("voices/preview/", derivatives.preview, "POST")
for family, kind in [("audiobooks", "audio"), ("translations", "translation")]:
    register(
        family + "/<uuid:pk>/chapters/",
        derivatives.derivative,
        "GET",
        op="chapters",
        kind=kind,
    )
register(
    "audiobooks/<uuid:pk>/download/",
    derivatives.derivative,
    "GET",
    op="download",
    kind="audio",
)
register(
    "translations/<uuid:pk>/revise/",
    derivatives.derivative,
    "POST",
    op="revise",
    kind="translation",
)
for name in ("tasks", "translations", "audiobooks"):
    register(name + "/<uuid:pk>/", media_api.task, "GET")
for op in ("retry", "cancel"):
    register("tasks/<uuid:pk>/" + op + "/", media_api.task, "POST", op=op)
register("audiobooks/<uuid:pk>/stream/<int:index>/", media_api.listen, "GET")
register("covers/<uuid:pk>/", media_api.cover, "GET")
for name in ("voices", "narration-presets", "background-sounds"):
    register(name + "/", extra.catalog, "GET", op=name)
for route, op, methods in [
    ("authors/<uuid:pk>/", "authors", "GET"),
    ("authors/<uuid:pk>/follow/", "follow", "POST DELETE"),
    ("library/", "library", "GET"),
    ("library/history/", "history", "GET DELETE"),
    ("library/collections/", "collections", "GET POST"),
    ("library/collections/<uuid:pk>/", "collections", "GET PATCH DELETE"),
    ("comments/<uuid:pk>/", "comments", "PATCH DELETE"),
    ("notifications/", "notifications", "GET"),
    ("notifications/read-all/", "notifications", "POST"),
    ("author/dashboard/", "dashboard", "GET"),
    ("author/analytics/", "dashboard", "GET"),
]:
    register(route, community.community, methods, op=op)
for route, methods, op in [
    ("library/favorites/", "GET POST", "favorites"),
    ("library/favorites/<uuid:pk>/", "DELETE", "favorites"),
    ("bookmarks/", "GET POST", "bookmarks"),
    ("bookmarks/<uuid:pk>/", "PATCH DELETE", "bookmarks"),
    ("notes/", "GET POST", "notes"),
    ("notes/<uuid:pk>/", "PATCH DELETE", "notes"),
    ("reports/", "POST", "reports"),
    ("settings/", "GET PATCH", "preferences"),
]:
    register(route, library_api.library_items, methods, op=op)
register("facts/feed/", fact_feed.facts, "GET")
register("games/quiz/", games.quiz, "GET POST")
for mode in ("reading", "listening"):
    register(mode + "-progress/", extra.progress, "GET", mode=mode)
    register(mode + "-progress/<uuid:pk>/", extra.progress, "GET PUT", mode=mode)


def schema(r):
    return JsonResponse(
        {
            "openapi": "3.0.3",
            "info": {"title": "Litora API", "version": "1.0"},
            "paths": schema_paths,
        }
    )


def docs(r):
    return HttpResponse(
        '<meta charset="utf-8"><title>Litora API</title><link rel="stylesheet" href="/static/docs/swagger-ui.css"><div id="docs"></div><script src="/static/docs/swagger-ui-bundle.js"></script><script>SwaggerUIBundle({url:"/api/schema/",dom_id:"#docs",requestInterceptor:r=>{r.headers["X-CSRFToken"]=document.cookie.match(/csrftoken=([^;]+)/)?.[1]||"";return r}})</script>'
    )


def redoc(r):
    return HttpResponse(
        '<title>Litora API · ReDoc</title><redoc spec-url="/api/schema/"></redoc><script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>'
    )


urlpatterns = [
    path("", index),
    path("healthz/", health),
    path("admin/", admin.site.urls),
    path("api/v1/", include(routes)),
    path("api/docs/", docs),
    path("api/redoc/", redoc),
    path("api/schema/", schema),
]
