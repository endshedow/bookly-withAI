import json
import shutil
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch
from django.conf import settings
from django.test import TestCase, SimpleTestCase, override_settings
from rest_framework.test import APIClient
from .audio_engine import normalize_speech, speakable, capabilities
from .jobs import render_audio, process
from .models import User, Book, Edition, Variant, Shelf, QuizAttempt, QuizChallenge, DiscoveryHistory


class AudioFragmentTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.options = {"voice": "local-en-slt", "preset": "neutral"}
        if not (capabilities()["ffmpeg"] and capabilities()["ffprobe"]):
            self.skipTest("Requires FFmpeg and ffprobe")

    def synth(self, text, voice, path, *args):
        self.assertTrue(speakable(text))
        shutil.copyfile(settings.BASE_DIR / "demo/audio/0.mp3", path)

    def test_control_bytes_and_separators_are_not_synthesized(self):
        fragments = [("Hello", False, 0), ("\ufeff\u200b\x00\u2060 \xa0", False, 0), ("*** — …", False, 0), ("World", False, 0)]
        with patch("shelf.jobs.speech_parts", return_value=iter(fragments)), patch("shelf.audio_engine.local_speech", side_effect=self.synth) as synth:
            result = render_audio("ignored", self.options, self.folder, 0)
        self.assertEqual(synth.call_count, 2)
        self.assertEqual(result["skipped_fragments"], 2)
        self.assertEqual((self.folder / "0.list").read_text(), "file '0-0.mp3'\nfile '0-3.mp3'\n")
        self.assertFalse((self.folder / "0-1.part").exists())
        self.assertEqual(normalize_speech("Привет\x00\u200b мир"), "Привет мир")

    def test_legacy_fragments_keep_indices_and_changed_text_invalidates_cache(self):
        shutil.copyfile(settings.BASE_DIR / "demo/audio/0.mp3", self.folder / "0-2.mp3")
        (self.folder / "0-2.txt").write_text("Second")
        (self.folder / "0-2.json").write_text(json.dumps({"voice":"local-en-slt", "fallback":False}))
        with patch("shelf.jobs.speech_parts", return_value=iter([("First",False,0),("***",False,0),("Second",False,0)])), patch("shelf.audio_engine.local_speech", side_effect=self.synth) as synth:
            render_audio("ignored", self.options, self.folder, 0)
        self.assertEqual(synth.call_count, 1)
        self.assertIn("signature", json.loads((self.folder / "0-2.json").read_text()))
        with patch("shelf.jobs.speech_parts", return_value=iter([("First",False,0),("***",False,0),("Changed",False,0)])), patch("shelf.audio_engine.local_speech", side_effect=self.synth) as synth:
            render_audio("ignored", self.options, self.folder, 0)
        self.assertEqual(synth.call_count, 1)
        self.assertEqual(synth.call_args.args[0], "Changed")

    def test_invalid_local_output_retries_then_reports_exact_fragment(self):
        with patch("shelf.audio_engine.local_speech", side_effect=lambda text,voice,p,*args: p.write_bytes(b"")) as synth:
            with self.assertRaisesRegex(ValueError, "Глава 1, фрагмент 1"):
                render_audio("<p>Real text must not disappear.</p>", self.options, self.folder, 0)
        self.assertEqual(synth.call_count, 2)
        self.assertFalse((self.folder / "0.mp3").exists())
        self.assertFalse((self.folder / "0-0.part").exists())

    def test_whitespace_chunk_inside_long_paragraph(self):
        if not capabilities()["flite"]:
            self.skipTest("Requires flite")
        # The old splitter can emit all-space chunks inside a nonempty paragraph.
        result = render_audio("<p>Hello." + " " * 8000 + "The story continues.</p>", self.options, self.folder, 0)
        self.assertGreater(result["skipped_fragments"], 0)
        self.assertGreater(result["duration"], 0)

    def test_russian_dramatic_fallback_with_blank_fragments(self):
        if not capabilities()["espeak"]:
            self.skipTest("Requires espeak")
        with patch("shelf.audio_engine.online_speech", side_effect=ConnectionError("Test outage")) as online:
            result = render_audio("<p>Привет." + " " * 8000 + "История продолжается.</p><p>\u200b***</p>",
                                  {"voice":"ru-RU-DmitryNeural", "preset":"dramatic"}, self.folder, 0)
        self.assertEqual(online.call_count, 1)
        self.assertTrue(result["fallback"])
        self.assertEqual(result["voices_used"], ["local-ru-male"])
        self.assertGreater(result["skipped_fragments"], 0)
        self.assertGreater(result["duration"], 0)


class ProfileAndCatalogueTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("profile-reader", password="test-pass-123")
        self.client = APIClient()
        self.client.force_authenticate(self.u)
        self.book = Book.objects.create(author=self.u, title="Audio story", language="en", status="published", chapters=[{"id":str(uuid.uuid4()),"title":"First", "html":"<p>Hello.</p>"}])
        self.edition = Edition.objects.create(book=self.book, number=1, language="en", chapters=self.book.chapters)

    def make_audio(self, **extra):
        defaults = dict(edition=self.edition, owner=self.u, kind="audio", key=str(uuid.uuid4()), status="completed", options={"voice":"local-en-slt","preset":"neutral","translation":""}, result=[{"file":"0.mp3","duration":1,"title":"First","id":self.book.chapters[0]["id"]}])
        defaults.update(extra)
        return Variant.objects.create(**defaults)

    def ids(self):
        return {row["id"] for row in self.client.get("/api/v1/feed/?tab=audio").json()["results"]}

    def test_profile_stats_private_fresh_and_no_quiz_side_effect(self):
        Shelf.objects.create(user=self.u, book=self.book, completed_once=True, favorite=True)
        QuizAttempt.objects.create(user=self.u, challenge_id=uuid.uuid4(), perfect=True, correct=5, total=5)
        data=self.client.get("/api/v1/auth/me/").json()
        self.assertEqual(data["stats"]["level"],3)
        self.assertEqual(data["stats"]["books"],1)
        self.assertEqual(data["stats"]["perfect_quizzes"],1)
        self.assertEqual(data["stats"]["favorites"],1)
        self.assertEqual(QuizChallenge.objects.count(),0)
        self.assertEqual(DiscoveryHistory.objects.count(),0)
        from .api import profile
        self.assertNotIn("stats",profile(self.u))
        self.assertNotIn("email",profile(self.u))
        changed=self.client.patch("/api/v1/auth/me/",{"bio":"Люблю книги", "preferences":{"personal":False}},format="json")
        self.assertEqual(changed.status_code,200,changed.content)
        self.assertEqual(changed.json()["bio"],"Люблю книги")
        self.assertEqual(changed.json()["stats"]["level"],3)

    def test_catalogue_only_current_completed_allowed_audio_without_duplicates(self):
        v=self.make_audio(status="failed")
        self.assertNotIn(str(self.book.pk),self.ids())
        v.status="completed";v.save()
        self.make_audio()
        self.assertEqual(self.ids(),{str(self.book.pk)})
        self.assertEqual(len(self.client.get("/api/v1/feed/?tab=audio").json()["results"]),1)
        self.book.version=2;self.book.save()
        self.assertNotIn(str(self.book.pk),self.ids())
        self.book.version=1;self.book.allow_audio=False;self.book.save()
        self.assertNotIn(str(self.book.pk),self.ids())

    def test_translation_permissions_respected_in_audio_catalogue(self):
        v=self.make_audio(options={"translation":str(uuid.uuid4())})
        self.book.allow_translation=False;self.book.save()
        self.assertNotIn(str(self.book.pk),self.ids())
        v.options={"translation":""};v.save()
        self.assertIn(str(self.book.pk),self.ids())
        v.options={};v.save()
        self.assertIn(str(self.book.pk),self.ids())

    def test_real_generation_with_blank_chunks_becomes_listed(self):
        if not capabilities()["flite"]:
            self.skipTest("Requires flite")
        self.edition.chapters[0]["html"]="<p>Hello." + " " * 8000 + "The story continues.</p><p>\u200b\ufeff</p><p>***</p>"
        self.edition.save()
        with tempfile.TemporaryDirectory() as d, override_settings(MEDIA_ROOT=Path(d)):
            v=self.make_audio(status="pending",result=[])
            self.assertNotIn(str(self.book.pk),self.ids())
            process(v.pk)
            v.refresh_from_db()
            self.assertEqual(v.status,"completed",v.error)
            self.assertIn(str(self.book.pk),self.ids())
            self.assertGreater(v.result[0]["skipped_fragments"],0)
            response=self.client.get(f"/api/v1/audiobooks/{v.pk}/stream/0/",HTTP_RANGE="bytes=0-39")
            self.assertEqual(response.status_code,206)
            self.assertEqual(len(b"".join(response.streaming_content)),40)
