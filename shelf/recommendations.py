"""Rank the personal feed from saved reading/listening and explicit feedback."""
from collections import Counter
import math
from django.db.models import Case, When, Value, IntegerField
from .models import Shelf


def positive_number(value, threshold):
    if isinstance(value, bool):
        return False
    try:
        number = float(value)
        return math.isfinite(number) and number >= threshold
    except (TypeError, ValueError):
        return False


def engagement(row):
    if 0 < row.rating <= 2:
        return 0
    score = 4 * row.favorite + 3 * row.liked + max(0, row.rating - 3)
    score += 3 * (row.completed_once or row.shelf == "finished")
    progress = row.progress if isinstance(row.progress, dict) else {}
    chapters = row.book.chapters if isinstance(row.book.chapters, list) else []
    later = any(isinstance(ch, dict) and ch.get("id") == progress.get("chapter")
                for ch in chapters[1:])
    if later or positive_number(progress.get("within"), 200):
        score += 1
    listening = row.listening if isinstance(row.listening, dict) else {}
    if positive_number(listening.get("time"), 30) or positive_number(listening.get("index"), 1):
        score += 1
    return score


def personal_order(queryset, user):
    weights = Counter()
    rows = (Shelf.objects.filter(user=user, hidden=False, book__status="published")
            .select_related("book").order_by("-visited", "pk")[:500])
    for row in rows:
        genre = row.book.genre
        if genre.strip():
            weights[genre] += engagement(row)
    cases = [When(genre=genre, then=Value(weight)) for genre, weight in weights.items() if weight]
    if not cases:
        return queryset.order_by("-views", "-created", "pk")
    return queryset.annotate(affinity=Case(*cases, default=Value(0), output_field=IntegerField())).order_by(
        "-affinity", "-views", "-created", "pk")
