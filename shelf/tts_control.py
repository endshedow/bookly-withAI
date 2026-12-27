"""Serialize online TTS calls across web/worker processes sharing MEDIA_ROOT."""
import asyncio
from contextlib import asynccontextmanager
import fcntl
import math
import time
from django.conf import settings

REQUEST_GAP = 2.0
RETRY_DELAYS = (8.0, 25.0, 60.0)


@asynccontextmanager
async def online_slot():
    folder = settings.MEDIA_ROOT / 'tts-control'
    folder.mkdir(parents=True, exist_ok=True)
    cooldown = REQUEST_GAP
    with (folder / 'requests.lock').open('a+') as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                await asyncio.sleep(0.1)
        try:
            lock.seek(0)
            try:
                next_allowed = float(lock.read() or '0')
            except ValueError:
                next_allowed = 0
            delay = min(120, max(0, next_allowed - time.time())) if math.isfinite(next_allowed) else 0
            if delay:
                await asyncio.sleep(delay)

            def postpone(seconds):
                nonlocal cooldown
                cooldown = max(cooldown, seconds)

            yield postpone
        finally:
            lock.seek(0); lock.truncate()
            lock.write(str(time.time() + cooldown)); lock.flush()
            fcntl.flock(lock, fcntl.LOCK_UN)


def transient_error(error):
    from aiohttp import ClientConnectionError, ClientSSLError, ClientConnectorCertificateError
    from edge_tts.exceptions import ConnectionClosedBeforeAudio, IncompleteAudio

    if isinstance(error, (ClientSSLError, ClientConnectorCertificateError)):
        return False
    return isinstance(error, (TimeoutError, ConnectionError, ClientConnectionError,
                              ConnectionClosedBeforeAudio, IncompleteAudio))
