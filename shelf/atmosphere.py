import re
from .documents import plain

WORDS = {
    "rain": ("дожд", "ливень", "ливня", "капли", "rain", "downpour"),
    "storm": ("гроз", "гром", "молни", "thunder", "storm", "lightning"),
    "sea": (
        "море",
        "моря",
        "берег",
        "волн",
        "прилив",
        "бухт",
        "sea",
        "ocean",
        "tide",
        "shore",
        "island",
    ),
    "fire": (
        "камин",
        "огонь",
        "угли",
        "костер",
        "костёр",
        "fireplace",
        "embers",
        "hearth",
    ),
    "forest": ("лес", "сосн", "дерев", "forest", "pine", "woodland"),
    "wind": ("ветер", "ветр", "wind", "breeze"),
    "city": ("улиц", "город", "станци", "city", "street", "station", "platform"),
    "library": ("книг", "библиотек", "library", "shelf", "pages"),
    "space": ("космос", "планет", "орбит", "orbit", "space", "planet"),
}


def detect(chapter):
    words = re.findall(r"[^\W\d_]+", plain(chapter["html"]).lower())
    counts = {
        k: sum(any(w.startswith(a) for a in roots) for w in words)
        for k, roots in WORDS.items()
    }
    best = max(counts, key=counts.get)
    confidence = round(min(1, counts[best] / 3), 2)
    return dict(
        sound=best if confidence >= 0.6 else "", confidence=confidence, version=1
    )
