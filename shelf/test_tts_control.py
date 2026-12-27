import asyncio
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch, AsyncMock
from django.test import SimpleTestCase, override_settings
from edge_tts.exceptions import ConnectionClosedBeforeAudio, NoAudioReceived
from .audio_engine import online_speech
from .tts_control import online_slot


class TTSControlTests(SimpleTestCase):
    def test_transient_failures_have_three_attempts_and_shared_cooldowns(self):
        delays=[];calls=[]
        @asynccontextmanager
        async def slot():yield delays.append
        class Speech:
            def __init__(self,*args,**kwargs):calls.append(kwargs)
            async def save(self,path):raise ConnectionClosedBeforeAudio('test closure')
        with tempfile.TemporaryDirectory() as d,patch('shelf.tts_control.online_slot',slot),patch('edge_tts.Communicate',Speech):
            with self.assertRaises(ConnectionClosedBeforeAudio):
                online_speech('Проверка.','ru-RU-DmitryNeural',Path(d)/'0.part','+0%','+0Hz','+0%')
        self.assertEqual(len(calls),3)
        self.assertTrue(all(call['max_retries']==0 for call in calls))
        self.assertEqual(delays,[8,25,60])

    def test_finished_without_audio_is_not_retried(self):
        calls=[];delays=[]
        @asynccontextmanager
        async def slot():yield delays.append
        class Speech:
            def __init__(self,*args,**kwargs):calls.append(kwargs)
            async def save(self,path):raise NoAudioReceived('unpronounceable')
        with tempfile.TemporaryDirectory() as d,patch('shelf.tts_control.online_slot',slot),patch('edge_tts.Communicate',Speech):
            with self.assertRaises(NoAudioReceived):
                online_speech('Проверка.','ru-RU-DmitryNeural',Path(d)/'0.part','+0%','+0Hz','+0%')
        self.assertEqual(len(calls),1);self.assertEqual(delays,[])

    def test_shared_slot_remembers_cooldown(self):
        async def requests():
            async with online_slot():pass
            async with online_slot() as postpone:postpone(25)
        with tempfile.TemporaryDirectory() as d,override_settings(MEDIA_ROOT=Path(d)),patch('shelf.tts_control.time.time',return_value=100),patch('shelf.tts_control.asyncio.sleep',new_callable=AsyncMock) as sleep:
            asyncio.run(requests())
            sleep.assert_awaited_once_with(2)
            self.assertEqual(float((Path(d)/'tts-control/requests.lock').read_text()),125)

    def test_concurrent_slots_do_not_overlap_and_release_on_error(self):
        active=0;maximum=0
        async def request(fail=False):
            nonlocal active,maximum
            try:
                async with online_slot():
                    active+=1;maximum=max(maximum,active)
                    try:
                        await asyncio.sleep(.01)
                        if fail:raise ValueError('test')
                    finally:active-=1
            except ValueError:pass
        async def main():await asyncio.gather(request(True),request())
        with tempfile.TemporaryDirectory() as d,override_settings(MEDIA_ROOT=Path(d)),patch('shelf.tts_control.REQUEST_GAP',0):
            asyncio.run(main())
        self.assertEqual(maximum,1);self.assertEqual(active,0)
