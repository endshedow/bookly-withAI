import tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APIClient
from .models import User, Book, Variant, Edition
from .jobs import process
from .documents import extract, plain


class LiteratureFlow(TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.override = override_settings(MEDIA_ROOT=Path(self.folder.name))
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.author = User.objects.create_user(
            "Writer", password="safe-pass-123", is_author=True
        )
        self.reader = User.objects.create_user("Reader", password="safe-pass-123")
        self.c = APIClient()
        self.c.force_authenticate(self.author)
        self.base = "/api/v1/books/"
        resp = self.c.post(
            self.base,
            {
                "title": "Test",
                "chapters": [
                    {"title": "One", "html": "<p>Hello</p><script>bad()</script>"}
                ],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.id = resp.json()["id"]
        self.url = self.base + self.id + "/"

    def publish(self):
        self.assertEqual(self.c.post(self.url + "publish/").status_code, 200)

    def test_private_draft_and_sanitization(self):
        self.assertNotIn("script", self.c.get(self.url).json()["chapters"][0]["html"])
        self.c.force_authenticate(self.reader)
        self.assertEqual(self.c.get(self.url).status_code, 404)
        self.c.force_authenticate(self.author)
        self.publish()
        self.c.force_authenticate(self.reader)
        self.assertEqual(
            self.c.patch(self.url, {"title": "No"}, format="json").status_code, 403
        )
        self.assertEqual(self.c.post(self.url + "unpublish/").status_code, 403)

    def test_import_and_versions(self):
        f = SimpleUploadedFile("story.md", "# One\nFirst\n# Two\nSecond".encode())
        data = self.c.post(self.url + "upload/", {"file": f}, format="multipart").json()
        self.assertEqual(len(data["chapters"]), 2)
        self.assertEqual(data["version"], 2)
        ids = [c["id"] for c in reversed(data["chapters"])]
        res = self.c.post(self.url + "chapters/reorder/", {"ids": ids}, format="json")
        self.assertEqual([c["id"] for c in res.json()], ids)
        self.assertEqual(Edition.objects.filter(book_id=self.id).count(), 3)

    def test_translation_and_audio_dedup(self):
        self.publish()
        self.c.force_authenticate(self.reader)
        url = self.url + "translations/generate/"
        job = self.c.post(url, {"language": "en"}, format="json").json()
        self.assertEqual(
            self.c.post(url, {"language": "en"}, format="json").json()["id"], job["id"]
        )
        with patch("shelf.jobs.translate", side_effect=lambda v, *a: v + " ok"):
            process(job["id"])
        self.assertEqual(
            self.c.post(url, {"language": "en"}, format="json").status_code, 200
        )
        url = self.url + "audiobooks/generate/"
        opts = {
            "language": "en",
            "voice": "en-US-JennyNeural",
            "narration_preset": "calm",
        }
        j = self.c.post(url, opts, format="json").json()
        with patch(
            "shelf.jobs.render_audio", return_value={"file": "0.mp3", "duration": 12}
        ):
            process(j["id"])
        self.assertEqual(self.c.post(url, opts, format="json").status_code, 200)
        self.c.force_authenticate(self.author)
        self.c.patch(self.url, {"allow_translation": False}, format="json")
        self.assertEqual(self.c.get("/api/v1/tasks/" + j["id"] + "/").status_code, 403)

    def test_real_audio_range_and_revocation(self):
        call_command("seed_demo", verbosity=0)
        j = Variant.objects.get(key="local-v1/en/local-en-slt/neutral/")
        url = "/api/v1/audiobooks/" + str(j.pk) + "/stream/0/"
        self.c.force_authenticate(self.reader)
        r = self.c.get(url, HTTP_RANGE="bytes=0-49")
        self.assertEqual(r.status_code, 206)
        self.assertEqual(len(b"".join(r.streaming_content)), 50)
        b = j.edition.book
        b.allow_download = False
        b.save()
        self.assertEqual(self.c.get(url + "?download=1").status_code, 403)
        b.status = "draft"
        b.save()
        self.assertEqual(self.c.get(url).status_code, 403)

    def test_library_social(self):
        self.publish()
        self.c.force_authenticate(self.reader)
        for rating in [3, 5]:
            self.assertEqual(
                self.c.post(
                    self.url + "rating/", {"rating": rating}, format="json"
                ).status_code,
                200,
            )
        self.assertEqual(self.c.get(self.url).json()["rating"], 5)
        self.c.put(
            self.url + "state/",
            {"favorite": True, "marks": [{"text": "private"}]},
            format="json",
        )
        comment = self.c.post(
            self.url + "reviews/", {"body": "A reader review"}, format="json"
        ).json()["id"]
        self.c.post("/api/v1/authors/" + str(self.author.pk) + "/follow/")
        self.assertEqual(
            self.c.get("/api/v1/library/").json()[0]["state"]["marks"][0]["text"],
            "private",
        )
        self.c.force_authenticate(self.author)
        self.assertEqual(
            self.c.delete("/api/v1/comments/" + comment + "/").status_code, 403
        )
        self.assertEqual(self.c.get(self.url).json()["state"], {})
        self.assertEqual(self.c.get("/api/v1/author/dashboard/").json()["followers"], 1)

    def test_registration(self):
        c = APIClient()
        r = c.post(
            "/api/v1/auth/register/",
            {
                "username": "Visitor",
                "password": "eight-plus",
                "email": "visitor@example.com",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(c.get("/api/v1/auth/me/").json()["username"], "Visitor")
        self.assertEqual(
            c.patch("/api/v1/auth/me/", {"is_author": True}, format="json").status_code,
            200,
        )

    def test_csrf_refresh_logout(self):
        c = APIClient(enforce_csrf_checks=True)
        url = "/api/v1/auth/"
        c.get(url + "me/")
        credentials = {"username": "Writer", "password": "safe-pass-123"}
        self.assertEqual(
            c.post(url + "login/", credentials, format="json").status_code, 403
        )
        res = c.post(
            url + "login/",
            credentials,
            format="json",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.cookies["litora_refresh"]["httponly"])
        csrf = c.cookies["csrftoken"].value
        self.assertEqual(
            c.post(url + "refresh/", HTTP_X_CSRFTOKEN=csrf).status_code, 200
        )
        self.assertEqual(
            c.post(url + "logout/", HTTP_X_CSRFTOKEN=csrf).status_code, 200
        )
        self.assertIn(
            c.post(url + "refresh/", HTTP_X_CSRFTOKEN=csrf).status_code, (401, 403)
        )

    def test_background_import_private(self):
        f = SimpleUploadedFile(
            "test.md", b"# One\nA first chapter.\n# Two\nA second chapter."
        )
        res = self.c.post(self.url + "upload/?async=1", {"file": f}, format="multipart")
        self.assertEqual(res.status_code, 202)
        job = res.json()["id"]
        self.c.force_authenticate(self.reader)
        self.assertEqual(self.c.get("/api/v1/tasks/" + job + "/").status_code, 403)
        process(job)
        self.c.force_authenticate(self.author)
        self.assertEqual(
            self.c.get("/api/v1/tasks/" + job + "/").json()["status"], "completed"
        )
        book = self.c.get(self.url).json()
        self.assertEqual(book["language"], "en")
        self.assertEqual(book["chapter_count"], 2)
        self.assertEqual(book["status"], "draft")

    def test_actual_local_generation(self):
        import shutil, subprocess

        if not shutil.which("ffmpeg") or " flite " not in subprocess.check_output(
            ["ffmpeg", "-hide_banner", "-filters"], text=True, stderr=subprocess.STDOUT
        ):
            self.skipTest("Requires FFmpeg with flite")
        self.c.patch(self.url, {"language": "en"}, format="json")
        self.publish()
        self.c.force_authenticate(self.reader)
        data = {"language": "en", "voice": "local-en-slt", "narration_preset": "calm"}
        url = self.url + "audiobooks/generate/"
        res = self.c.post(url, data, format="json")
        self.assertEqual(res.status_code, 202, res.content)
        job = res.json()["id"]
        process(job)
        j = Variant.objects.get(pk=job)
        self.assertEqual(j.status, "completed", j.error)
        self.assertGreater(j.result[0]["duration"], 0)
        self.c.force_authenticate(self.author)
        self.assertEqual(self.c.post(url, data, format="json").json()["id"], job)
        self.assertEqual(
            self.c.get("/api/v1/audiobooks/" + job + "/stream/0/").status_code, 200
        )
