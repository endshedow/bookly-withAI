"""Wikipedia discovery, durable cache and separate per-reader anti-repeat histories."""
import json
import random
import re
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote
import requests
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from .models import DiscoveryHistory, DiscoveryItem, Book
from .documents import plain

HEADERS = {"User-Agent": "LITORA/1.1 (educational reading application)"}
HISTORY_LIMIT = 500


def fetch_wikipedia(language):
    response = requests.get(
        f"https://{language}.wikipedia.org/w/api.php",
        params={"action": "query", "generator": "random", "grnnamespace": 0,
                "grnlimit": 20, "prop": "extracts|info|pageprops", "inprop": "url",
                "exintro": 1, "explaintext": 1, "exchars": 850,
                "format": "json", "formatversion": 2},
        headers=HEADERS, timeout=(5, 12),
    )
    response.raise_for_status()
    items = []
    for page in response.json().get("query", {}).get("pages", []):
        summary = re.sub(r"\s+", " ", page.get("extract", "")).strip()
        title = page.get("title", "").strip()
        if (page.get("ns") != 0 or not title or len(summary) < 100
                or "disambiguation" in page.get("pageprops", {})):
            continue
        items.append({"id": f"wiki:{language}:{page['pageid']}", "title": title,
                      "summary": summary[:1000],
                      "source": f"https://{language}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
                      "online": True, "provider": "Wikipedia", "license": "CC BY-SA",
                      "fetched_at": timezone.now().isoformat()})
    return items


def fallback_items(language):
    seeds = json.loads(Path(__file__).with_name("discovery_seeds.json").read_text())
    return [{"id": f"seed:{language}:{i}", "title": row[language][0],
             "summary": row[language][1], "online": False, "provider": "LITORA",
             "source": f"https://{language}.wikipedia.org/wiki/{quote(row[language][0].replace(' ', '_'))}",
             "fetched_at": None} for i, row in enumerate(seeds)]


def history_key(request, language, channel):
    if request.user.is_authenticated:
        owner = str(request.user.pk)
    else:
        if not request.session.session_key:
            request.session.create()
        owner = request.session.session_key
    return f"{channel}:{language}:{owner}"


def identity(item):
    return item["title"].strip().casefold()


def select_items(request, language, channel, count):
    key = history_key(request, language, channel)
    history, _ = DiscoveryHistory.objects.get_or_create(key=key)
    if request.query_params.get("restart") == "1":
        history.seen = []
        history.save(update_fields=["seen", "updated"])
    seen = set(history.seen)
    cached = list(DiscoveryItem.objects.filter(language=language).order_by("-fetched")[:400])
    recent = timezone.now() - timedelta(hours=6)
    unseen = [row for row in cached if identity(row.data) not in seen and row.fetched > recent]
    provider_error = False
    # Refill when the current reader runs out; cool down shared provider failures.
    if len(unseen) < count and cache.add(f"discovery-fetch:{language}", True, 15):
        try:
            received = fetch_wikipedia(language)
            if not received:
                raise ValueError("No suitable articles")
            for item in received:
                DiscoveryItem.objects.update_or_create(key=item["id"], defaults={"language": language, "data": item})
            cache.delete(f"discovery-down:{language}")
        except (requests.RequestException, ValueError, TypeError, KeyError):
            provider_error = True
            cache.set(f"discovery-down:{language}", True, 60)
        cached = list(DiscoveryItem.objects.filter(language=language).order_by("-fetched")[:400])
    provider_error = provider_error or bool(cache.get(f"discovery-down:{language}"))
    remote = [row.data for row in cached]
    # Source excerpts are retained for offline use; seed text is explicitly labelled.
    for book in Book.objects.filter(kind="fact", language=language, status="published").exclude(source="").order_by("-created")[:50]:
        remote.append({"id": "book:" + str(book.pk), "title": book.title,
                       "summary": plain(book.chapters[0]["html"])[:1000] if book.chapters else book.description,
                       "source": book.source, "online": False, "provider": "LITORA", "book_id": str(book.pk)})
    known = set()
    unique = []
    for item in remote + fallback_items(language):
        if identity(item) not in known:
            known.add(identity(item))
            unique.append(item)
    pool = unique
    with transaction.atomic():
        history = DiscoveryHistory.objects.select_for_update().get(pk=key)
        seen = set(history.seen)
        fresh = [item for item in pool if identity(item) not in seen and not item["id"].startswith("seed:")]
        backup = [item for item in pool if identity(item) not in seen and item["id"].startswith("seed:")]
        random.shuffle(fresh)
        random.shuffle(backup)
        chosen = (fresh + backup)[:count]
        history.seen = (history.seen + [identity(item) for item in chosen])[-HISTORY_LIMIT:]
        history.save(update_fields=["seen", "updated"])
    return chosen, pool, {"provider_unavailable": provider_error, "exhausted": not chosen,
                         "history_limit": HISTORY_LIMIT}


def make_question(item, pool, language):
    # Recognition exercise uses a source excerpt, never an invented factual answer.
    summary = item["summary"]
    description = re.split(r"\s+[—–]\s+|\s+(?:is|are|was|were)\s+", summary, maxsplit=1)
    clue = description[1] if len(description) == 2 else summary
    title = item["title"]
    for name in [title, re.sub(r"\s*\([^)]*\)", "", title).strip()]:
        if name:
            clue = re.sub(re.escape(name), "…", clue, flags=re.IGNORECASE)
    alternatives = list({row["title"] for row in pool if row["title"] != title})
    choices = random.sample(alternatives, min(3, len(alternatives))) + [title]
    random.shuffle(choices)
    return {"id": item["id"], "title": "Wikipedia" if item["online"] else "LITORA",
            "question": ("О чём это описание?\n" if language == "ru" else "What does this describe?\n") + clue,
            "choices": choices, "answer": choices.index(title), "explanation": summary,
            "source": item["source"], "online": item["online"]}
