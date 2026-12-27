from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .translation import ProviderError, TranslationSession, mymemory, split_bytes, translate


class TranslationTests(TestCase):
    def test_utf8_limit_and_roundtrip(self):
        for text in ("Я 🌊 читаю книги. " * 80, "ё" * 601, "word " * 600):
            pieces = list(split_bytes(text, 500))
            self.assertEqual("".join(pieces), text)
            self.assertTrue(all(len(piece.encode()) <= 500 for piece in pieces))

    def test_fallback_html_cache_and_cooldown(self):
        calls = []

        def service(url, params):
            if "google" in url:
                calls.append("google")
                raise ProviderError("лимит", 300)
            self.assertEqual(params["langpair"], "ru|en")
            self.assertLessEqual(len(params["q"].encode()), 500)
            calls.append(params["q"])
            return {"responseStatus": "200", "responseData": {"translatedText": "Books &amp; tea"}}

        original = "<p> Я читаю <b>книги</b> и " + ("продолжаю " * 70) + ".</p>"
        with TemporaryDirectory() as directory, patch("shelf.translation.request_json", side_effect=service):
            folder = Path(directory)
            session = TranslationSession()
            output = translate(original, "ru", "en", folder, session)
            self.assertIn("Books &amp; tea <b>Books &amp; tea</b> Books &amp; tea", output)
            self.assertEqual(calls.count("google"), 1)
            self.assertGreaterEqual(len(calls), 5)
            calls.clear()
            self.assertEqual(translate(original, "ru", "en", folder), output)
            self.assertEqual(calls, [])

    def test_quota_messages_are_never_used_as_book_text(self):
        for response in (
            {"responseStatus": 429, "quotaFinished": True, "responseData": {"translatedText": "Daily limit"}},
            {"responseStatus": 403, "responseData": {"translatedText": "Invalid request"}},
            {"responseStatus": 200, "responseData": {"translatedText": ""}},
        ):
            with self.subTest(response=response), patch("shelf.translation.request_json", return_value=response):
                with self.assertRaises(ProviderError):
                    mymemory("Солнце встало", "ru", "en")
