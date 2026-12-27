import tempfile
from pathlib import Path
from unittest.mock import patch
import requests
from django.core.cache import cache
from django.test import TestCase, SimpleTestCase
from rest_framework.test import APIClient
from .models import User, QuizChallenge, QuizAttempt, DiscoveryItem, Book
from .audio_engine import capabilities, preflight
from .jobs import render_audio, probe
from .discovery import fetch_wikipedia


class DiscoveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("quiz-reader", password="test-pass-123")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.network = patch("shelf.discovery.fetch_wikipedia", side_effect=requests.ConnectionError("offline"))
        self.network.start()
        self.addCleanup(self.network.stop)

    def test_six_offline_rounds_do_not_repeat_and_require_explicit_restart(self):
        seen = set()
        for _ in range(6):
            response = self.client.get("/api/v1/games/quiz/?lang=ru")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            ids = {q["id"] for q in data["questions"]}
            self.assertEqual(len(ids), 5)
            self.assertFalse(ids & seen)
            self.assertTrue(all("answer" not in q and "source" not in q for q in data["questions"]))
            seen.update(ids)
        data = self.client.get("/api/v1/games/quiz/?lang=ru").json()
        self.assertTrue(data["exhausted"])
        self.assertEqual(data["questions"], [])
        self.assertEqual(len(self.client.get("/api/v1/games/quiz/?lang=ru&restart=1").json()["questions"]), 5)

    def test_grading_replay_tampering_cross_user_and_details(self):
        data = self.client.get("/api/v1/games/quiz/").json()
        challenge = QuizChallenge.objects.get(user=self.user)
        keys = [q["answer"] for q in challenge.questions]
        url = "/api/v1/games/quiz/"
        for bad in ([], [True] * 5, [9] * 5):
            self.assertEqual(self.client.post(url, {"token": data["token"], "answers": bad}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"token": data["token"] + "x", "answers": keys}, format="json").status_code, 400)
        other = User.objects.create_user("other")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.post(url, {"token": data["token"], "answers": keys}, format="json").status_code, 400)
        self.client.force_authenticate(self.user)
        result = self.client.post(url, {"token": data["token"], "answers": keys}, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["level"], 2)
        self.assertEqual(len(result.json()["review"]), 5)
        self.assertEqual(self.client.post(url, {"token": data["token"], "answers": keys}, format="json").status_code, 400)
        self.assertEqual(QuizAttempt.objects.count(), 1)

    def test_facts_anonymous_history_languages_and_new_articles(self):
        self.client.force_authenticate(None)
        first = self.client.get("/api/v1/facts/feed/?lang=ru").json()
        second = self.client.get("/api/v1/facts/feed/?lang=ru").json()
        self.assertFalse({x['id'] for x in first['results']} & {x['id'] for x in second['results']})
        english = self.client.get("/api/v1/facts/feed/?lang=en").json()
        self.assertEqual(len(english['results']), 10)
        cache.clear()
        item = {"id": "wiki:ru:777", "title": "Новая научная статья", "summary": "Материал, полученный из нового ответа API.", "source": "https://ru.wikipedia.org/wiki/Test", "online": True}
        with patch("shelf.discovery.fetch_wikipedia", return_value=[item]):
            new = self.client.get("/api/v1/facts/feed/?lang=ru").json()
        self.assertIn(item['id'], [x['id'] for x in new['results']])
        self.assertTrue(DiscoveryItem.objects.filter(key=item['id']).exists())
        self.assertFalse(new['provider_unavailable'])

    def test_fact_history_separate_from_quiz_and_published_custom_facts_preserved(self):
        Book.objects.create(author=self.user, title="Авторский факт", kind="fact", language="ru", status="published", source="https://example.org/source", description="Проверенный авторский материал.")
        facts = self.client.get("/api/v1/facts/feed/").json()
        self.assertIn("Авторский факт", [f["title"] for f in facts["results"]])
        self.assertEqual(len(self.client.get("/api/v1/games/quiz/").json()["questions"]), 5)


class ProviderTests(SimpleTestCase):
    @patch("shelf.discovery.requests.get")
    def test_wikipedia_filters_invalid_pages_and_uses_fixed_source_host(self, get):
        get.return_value.json.return_value = {"query": {"pages": [
            {"ns": 0, "pageid": 8, "title": "Valid", "extract": "A useful factual description. " * 8, "fullurl": "javascript:alert(1)"},
            {"ns": 0, "pageid": 9, "title": "Disambiguation", "extract": "Long text " * 30, "pageprops": {"disambiguation": ""}},
            {"ns": 1, "title": "Talk", "extract": "Talk " * 50},
        ]}}
        items = fetch_wikipedia("en")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "https://en.wikipedia.org/wiki/Valid")
        self.assertEqual(get.call_args.kwargs["timeout"], (5, 12))

    @patch("shelf.audio_engine.capabilities", return_value={"ffmpeg": False, "ffprobe": False})
    def test_missing_tools_get_actionable_error(self, _):
        with self.assertRaisesRegex(ValueError, "sudo apt install"):
            preflight("ru-RU-DmitryNeural")

    def test_real_mp3_and_online_failure_falls_back_without_repeating_network(self):
        caps = capabilities()
        if not (caps["ffmpeg"] and caps["ffprobe"] and caps["flite"]):
            self.skipTest("Needs FFmpeg with flite")
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            with patch("shelf.audio_engine.online_speech", side_effect=ConnectionError("offline")) as online:
                result = render_audio("<p>Hello reader.</p><p>This is the second paragraph.</p>", {"voice": "en-US-JennyNeural", "preset": "neutral"}, folder, 0)
                self.assertEqual(online.call_count, 1)
                self.assertTrue(result["fallback"])
                self.assertGreater(probe(folder / result["file"]), 0)
                self.assertIn("local-en-slt", result["voices_used"])
                # A partially corrupted fragment is rebuilt; healthy fragments are reused.
                (folder / "0-0.mp3").write_bytes(b"broken")
                again = render_audio("<p>Hello reader.</p><p>This is the second paragraph.</p>", {"voice": "en-US-JennyNeural", "preset": "neutral"}, folder, 0)
                self.assertTrue(again["fallback"])
                self.assertEqual(online.call_count, 1)

    def test_empty_text_reports_reason(self):
        if not capabilities()["ffmpeg"] or not capabilities()["ffprobe"]:
            self.skipTest("Needs FFmpeg")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "нет текста"):
                render_audio("<p> </p>", {"voice": "en-US-JennyNeural", "preset": "neutral"}, Path(d), 0)

    def test_real_russian_local_mp3(self):
        caps = capabilities()
        if not (caps["ffmpeg"] and caps["ffprobe"] and caps["espeak"]):
            self.skipTest("Needs FFmpeg and espeak-ng")
        with tempfile.TemporaryDirectory() as d:
            result = render_audio("<p>Добро пожаловать в Литору.</p><p>— Начинаем читать.</p>", {"voice": "local-ru-male", "preset": "neutral"}, Path(d), 0)
            self.assertGreater(result["duration"], 0)
            self.assertFalse(result["fallback"])
            self.assertEqual(set(result["voices_used"]), {"local-ru-male", "local-ru-female"})
