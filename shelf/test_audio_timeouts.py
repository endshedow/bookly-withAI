import asyncio
import json
import shutil
import tempfile
from pathlib import Path
from contextlib import asynccontextmanager
from unittest.mock import patch
from django.conf import settings
from django.test import SimpleTestCase
from .audio_engine import online_parts, online_speech, capabilities
from .jobs import render_audio, probe


@asynccontextmanager
async def no_wait_slot():
    yield lambda seconds: None


class OnlineRecoveryTests(SimpleTestCase):
    def setUp(self):
        if not all(capabilities()[k] for k in ('ffmpeg','ffprobe')):
            self.skipTest('Requires FFmpeg/ffprobe')
        self.enterContext(patch("shelf.tts_control.online_slot", no_wait_slot))
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.fixture=settings.BASE_DIR/'demo/audio/0.mp3'
        self.args=('ru-RU-DmitryNeural',self.folder/'0-4.part','+0%','+0Hz','+0%')

    def test_subdivision_preserves_all_text_and_limits_unicode_chunks(self):
        for text in ['Привет. '+('Продолжение истории! '*200), '字'*4000, 'A'+(' '*3000)+'B', 'слово'*1000]:
            parts=list(online_parts(text))
            self.assertEqual(''.join(parts),text)
            self.assertTrue(all(0<len(part)<=800 for part in parts))

    def test_timeout_resume_skips_completed_subparts_and_rejects_corrupt_cache(self):
        text=('Первая история. '*65)+('Вторая история. '*65)
        calls=[];fail=[3];fixture=self.fixture
        class Speech:
            def __init__(self,text,voice,**options):
                self.text=text;calls.append(text)
                self.options=options
            async def save(self,destination):
                if self.text == list(online_parts(text.strip()))[1] and fail[0]:
                    fail[0]-=1;Path(destination).write_bytes(b'partial')
                    raise TimeoutError('test receive timeout')
                shutil.copyfile(fixture,destination)
        with patch('edge_tts.Communicate',Speech):
            with self.assertRaises(TimeoutError):online_speech(text,*self.args)
            self.assertFalse(self.args[1].exists())
            self.assertEqual(len(list(self.folder.rglob('*.mp3'))),1)
            self.assertEqual(list(self.folder.rglob('*.part')),[])
            online_speech(text,*self.args)
            parts=list(online_parts(text.strip()))
            self.assertEqual(calls,parts[:1]+[parts[1]]*3+parts[1:])
            self.assertGreater(probe(self.args[1]),0)
            calls.clear()
            online_speech(text,*self.args)
            self.assertEqual(calls,[])
            cached=next(self.folder.rglob('1.mp3'));cached.write_bytes(b'corrupt')
            online_speech(text,*self.args)
            self.assertEqual(calls,[parts[1]])

    def test_overall_deadline_cleans_partial_file(self):
        class SlowSpeech:
            def __init__(self,*args,**kwargs):pass
            async def save(self,destination):
                Path(destination).write_bytes(b'partial')
                await asyncio.sleep(1)
        with patch('edge_tts.Communicate',SlowSpeech),patch('shelf.audio_engine.ONLINE_REQUEST_SECONDS',0.01):
            with self.assertRaises(TimeoutError):online_speech('Короткий текст.',*self.args)
        self.assertFalse(self.args[1].exists())
        self.assertEqual(list(self.folder.rglob('*.part')),[])

    def test_old_four_fragments_survive_retry_of_fifth(self):
        first=['Первый.','Второй.','Третий.','Четвёртый.']
        fifth='Продолжение истории. '*100
        snapshots={}
        for n,text in enumerate(first):
            path=self.folder/f'0-{n}.mp3';shutil.copyfile(self.fixture,path)
            path.with_suffix('.txt').write_text(text)
            path.with_suffix('.json').write_text(json.dumps({'voice':'ru-RU-DmitryNeural','fallback':False}))
            snapshots[path]=path.stat().st_mtime_ns
        calls=[];fixture=self.fixture
        class Speech:
            def __init__(self,text,*args,**kwargs):self.text=text
            async def save(self,destination):
                calls.append(self.text)
                if len(calls)==2:raise TimeoutError('one outage')
                shutil.copyfile(fixture,destination)
        parts=[(text,False,0) for text in first+[fifth]]
        with patch('shelf.jobs.speech_parts',return_value=iter(parts)),patch('edge_tts.Communicate',Speech),patch('time.sleep'):
            result=render_audio('ignored',{'voice':'ru-RU-DmitryNeural','preset':'neutral','allow_fallback':False},self.folder,0)
        for path,mtime in snapshots.items():self.assertEqual(path.stat().st_mtime_ns,mtime)
        expected=list(online_parts(fifth.strip()))
        self.assertEqual(calls,expected[:2]+expected[1:])
        self.assertEqual((self.folder/'0.list').read_text(),''.join(f"file '0-{n}.mp3'\n" for n in range(5)))
        self.assertFalse(result['fallback'])
        self.assertGreater(result['duration'],0)
