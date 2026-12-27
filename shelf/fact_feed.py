"""Fresh encyclopedia excerpts with source links and a durable offline fallback."""
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .discovery import select_items


@api_view(["GET"])
def facts(request):
    language = "en" if request.query_params.get("lang") == "en" else "ru"
    items, _, meta = select_items(request, language, "facts", 10)
    response = Response({"results": items, **meta})
    response["Cache-Control"] = "private, no-store"
    return response
