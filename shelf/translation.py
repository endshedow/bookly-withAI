"""Translate the text nodes of sanitized chapter HTML and keep resumable results."""
import hashlib
import html
import json
import os
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ProviderError(ValueError):
    def __init__(self, message, cooldown=0):
        super().__init__(message)
        self.cooldown = cooldown


def request_json(url, params):
    request = Request(url + "?" + urlencode(params), headers={"User-Agent": "Litora/2"})
    try:
        with urlopen(request, timeout=12) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code == 429:
            raise ProviderError("исчерпан лимит запросов", 300) from exc
        raise ProviderError(f"ответ HTTP {exc.code}", 60) from exc
    except URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise ProviderError("ошибка сертификата HTTPS. Проверьте дату и время", 60) from exc
        raise ProviderError("нет соединения", 30) from exc
    except (TimeoutError, OSError, ValueError) as exc:
        raise ProviderError("нет ответа или получен повреждённый ответ", 30) from exc


def split_bytes(text, limit):
    """Prefer whole sentences and words. Joining the pieces restores the input."""
    raw = text.encode()
    while len(raw) > limit:
        prefix = raw[:limit].decode(errors="ignore")
        stops = list(re.finditer(r"[.!?…]\s+|\n+", prefix))
        if not stops or stops[-1].end() < len(prefix) // 3:
            stops = list(re.finditer(r"\s+", prefix))
        piece = prefix[:stops[-1].end()] if stops else prefix
        yield piece
        raw = raw[len(piece.encode()):]
    if raw:
        yield raw.decode()


def checked(text, source, original):
    if not isinstance(text, str) or not text.strip():
        raise ProviderError("пустой перевод")
    text = text.strip()
    letters = r"[А-Яа-яЁё]" if source == "ru" else r"[A-Za-z]"
    if text.casefold() == original.strip().casefold() and len(re.findall(letters, original)) > 12:
        raise ProviderError("сервис вернул исходный текст")
    return text


def google(text, source, target):
    data = request_json("https://translate.googleapis.com/translate_a/single", {
        "client": "gtx", "sl": source, "tl": target, "dt": "t", "q": text,
    })
    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        raise ProviderError("неожиданный ответ", 30)
    parts = [row[0] for row in data[0] if isinstance(row, list) and row and isinstance(row[0], str)]
    return checked("".join(parts), source, text)


def mymemory(text, source, target):
    data = request_json("https://api.mymemory.translated.net/get", {
        "q": text, "langpair": f"{source}|{target}", "mt": 1,
    })
    if not isinstance(data, dict):
        raise ProviderError("неожиданный ответ")
    status = str(data.get("responseStatus"))
    if data.get("quotaFinished") is True or status == "429":
        raise ProviderError("исчерпан дневной лимит запросов", 3600)
    if status != "200" or not isinstance(data.get("responseData"), dict):
        raise ProviderError("сервис отклонил запрос")
    answer = data["responseData"].get("translatedText")
    if isinstance(answer, str) and answer.upper().startswith(("MYMEMORY WARNING:", "QUERY LENGTH LIMIT EXCEEDED", "INVALID LANGUAGE PAIR")):
        raise ProviderError("сервис отклонил запрос")
    return checked(html.unescape(answer) if isinstance(answer, str) else "", source, text)


class TranslationSession:
    def __init__(self):
        self.provider = os.getenv("TRANSLATION_PROVIDER", "google")
        self.google_after = 0
        self.google_error = ""
        self.local = None

    def translate(self, fragment, source, target, folder):
        def cached(piece, fetch):
            text = piece.strip()
            if not any(ch.isalpha() for ch in text):
                return piece
            key = "\0".join(("v2", self.provider, source, target, text))
            cache = folder / (hashlib.sha256(key.encode()).hexdigest() + ".txt")
            if cache.exists():
                result = cache.read_text(encoding="utf-8")
            else:
                result = fetch(text)
                temp = cache.with_suffix(".tmp")
                temp.write_text(result, encoding="utf-8")
                temp.replace(cache)
            start = len(piece) - len(piece.lstrip())
            return piece[:start] + result + piece[start + len(text):]

        def machine(text):
            if self.provider == "argos":
                if self.local is None:
                    from argostranslate.translate import get_translation_from_codes
                    try:
                        self.local = get_translation_from_codes(source, target)
                    except (KeyError, IndexError) as exc:
                        raise ValueError(f"Argos: установите языковую модель {source} → {target}.") from exc
                if self.local is None:
                    raise ValueError(f"Argos: установите языковую модель {source} → {target}.")
                return checked(self.local.translate(text), source, text)
            if time.monotonic() >= self.google_after:
                try:
                    return google(text, source, target)
                except ProviderError as exc:
                    self.google_after = time.monotonic() + exc.cooldown
                    self.google_error = str(exc)
            try:
                return "".join(cached(part, lambda p: mymemory(p, source, target))
                               for part in split_bytes(text, 500))
            except ProviderError as exc:
                raise ValueError(f"Google: {self.google_error}. MyMemory: {exc}. Можно повторить позже.") from exc

        return "".join(cached(piece, machine) for piece in split_bytes(fragment, 2500))


def translate(value, source, target, folder, session=None):
    session = session or TranslationSession()
    nodes = re.split(r"(<[^>]+>)", value)
    for i in range(0, len(nodes), 2):
        if nodes[i].strip():
            result = session.translate(html.unescape(nodes[i]), source, target, folder)
            nodes[i] = html.escape(result, quote=False)
    return "".join(nodes)
