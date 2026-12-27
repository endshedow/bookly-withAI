import tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from .models import User, Book, Edition, Variant
from .jobs import render_audio


class NeuralOnlyTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user('quality-reader',password='test-pass')
        self.client=APIClient();self.client.force_authenticate(self.user)
        self.book=Book.objects.create(author=self.user,title='Test',language='ru',status='published')
        self.edition=Edition.objects.create(book=self.book,number=1,language='ru',chapters=[])

    def test_strict_failure_never_calls_local_even_with_fallback_marker(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);(folder/'local-fallback').touch()
            with patch('shelf.audio_engine.preflight'), patch('shelf.audio_engine.fallback_voice',return_value='local-ru-male'), patch('shelf.audio_engine.online_speech',side_effect=ConnectionError('test outage')) as online, patch('shelf.audio_engine.local_speech') as local:
                with self.assertRaisesRegex(ValueError,'Готовые части сохранены'):
                    render_audio('<p>Текст книги.</p>',{'voice':'ru-RU-DmitryNeural','preset':'neutral','allow_fallback':False},folder,0)
                self.assertEqual(online.call_count,1)
                local.assert_not_called()
                self.assertFalse((folder/'0.mp3').exists())

    def test_strict_request_creates_separate_variant_from_old_fallback(self):
        voice='ru-RU-DmitryNeural'
        old=Variant.objects.create(owner=self.user,edition=self.edition,kind='audio',status='completed',key=f'edge-v3/ru/{voice}/neutral/',options={'language':'ru','voice':voice,'preset':'neutral','translation':''},result=[{'fallback':True}])
        response=self.client.post(f'/api/v1/books/{self.book.pk}/audiobooks/generate/',{'language':'ru','voice':voice,'narration_preset':'neutral','allow_fallback':False},format='json')
        self.assertEqual(response.status_code,202,response.content)
        self.assertNotEqual(response.json()['id'],str(old.pk))
        created=Variant.objects.get(pk=response.json()['id'])
        self.assertTrue(created.key.endswith('/neural-only'))
        self.assertIs(created.options['allow_fallback'],False)
        again=self.client.post(f'/api/v1/books/{self.book.pk}/audiobooks/generate/',{'language':'ru','voice':voice,'narration_preset':'neutral','allow_fallback':False},format='json')
        self.assertEqual(again.json()['id'],str(created.pk))

    def test_strict_preview_does_not_reuse_old_fallback_sample(self):
        with tempfile.TemporaryDirectory() as d, override_settings(MEDIA_ROOT=Path(d)):
            old=Path(d)/'previews/ru-RU-DmitryNeural/neutral/preview.mp3'
            old.parent.mkdir(parents=True);old.write_bytes(b'old fallback')
            with patch('shelf.derivatives.render_audio',side_effect=ValueError('Neural unavailable')) as render:
                response=self.client.post('/api/v1/voices/preview/',{'voice':'ru-RU-DmitryNeural','narration_preset':'neutral','allow_fallback':False},format='json')
            self.assertEqual(response.status_code,503)
            self.assertIs(render.call_args.args[1]['allow_fallback'],False)
            self.assertEqual(old.read_bytes(),b'old fallback')
