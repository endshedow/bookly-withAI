"""Audio preflight and bounded online-to-local synthesis. No SSL verification bypasses."""
import asyncio
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import unicodedata


def normalize_speech(text):
    # Preserve letters/digits/punctuation; strip format markers and control bytes.
    return "".join(
        " " if c.isspace() else "" if unicodedata.category(c) in ("Cf", "Cc", "Cs") else c
        for c in text
    ).strip()


def speakable(text):
    return any(c.isalnum() for c in normalize_speech(text))


@lru_cache(maxsize=1)
def capabilities():
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    flite = False
    if ffmpeg:
        try:
            result = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=5)
            flite = " flite " in result.stdout
        except (OSError, subprocess.SubprocessError):
            pass
    return {"ffmpeg": bool(ffmpeg), "ffprobe": bool(ffprobe), "espeak": bool(espeak), "flite": flite}


def preflight(voice):
    caps = capabilities()
    if not caps["ffmpeg"] or not caps["ffprobe"]:
        raise ValueError("Для создания MP3 нужны ffmpeg и ffprobe. Kali/Debian: sudo apt install ffmpeg espeak-ng. Затем перезапустите сайт.")
    if voice.startswith("local-ru") and not caps["espeak"]:
        raise ValueError("Для русского локального голоса нужен espeak-ng. Kali/Debian: sudo apt install espeak-ng. Затем перезапустите сайт.")
    if voice.startswith("local-en") and not (caps["flite"] or caps["espeak"]):
        raise ValueError("Нужен FFmpeg с flite или espeak-ng для локального английского голоса.")


def fallback_voice(voice):
    caps = capabilities()
    if voice.startswith("ru-") and caps["espeak"]:
        return "local-ru-female" if "Svetlana" in voice else "local-ru-male"
    if voice.startswith("en-") and (caps["flite"] or caps["espeak"]):
        return "local-en-slt" if any(n in voice for n in ("Jenny", "Aria")) else "local-en-rms"
    return None


def local_speech(fragment, voice, destination, rate, volume):
    fragment = normalize_speech(fragment)
    if not speakable(fragment):
        raise ValueError("В фрагменте нет текста для озвучивания.")
    destination = Path(destination).resolve()
    src = destination.with_suffix(".txt")
    src.write_text(fragment, encoding="utf-8")
    if voice.startswith("local-en") and capabilities()["flite"]:
        engine = ["-f", "lavfi", "-i", "flite=textfile=" + src.name + ":voice=" + voice.split("-")[-1]]
    else:
        wav = src.with_suffix(".wav")
        language = "ru" if voice.startswith("local-ru") else "en-us"
        language += "+f3" if voice.endswith(("female", "slt")) else "+m2"
        subprocess.run([shutil.which("espeak-ng") or "espeak", "-v", language,
                        "-f", str(src), "-w", str(wav)], check=True, timeout=90, capture_output=True)
        engine = ["-i", wav.name]
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *engine,
                    "-af", f"atempo={1 + int(rate[:-1]) / 100},volume={1 + int(volume[:-1]) / 100}",
                    "-ar", "24000", "-ac", "1", "-f", "mp3", "-b:a", "64k", destination.name],
                   cwd=destination.parent, check=True, timeout=90, capture_output=True)


# A request has both an idle receive limit and a bounded overall lifetime.
ONLINE_CONNECT_SECONDS = 15
ONLINE_RECEIVE_SECONDS = 60
ONLINE_REQUEST_SECONDS = 180
ONLINE_CHUNK_CHARS = 800


def online_parts(text, size=ONLINE_CHUNK_CHARS):
    """Split only inside one existing fragment, without changing its outer index."""
    import re

    if size < 1:
        raise ValueError("Invalid online chunk size")
    while len(text) > size:
        window = text[:size]
        boundaries = [m.end() for m in re.finditer(r"[.!?…][\s]+", window)]
        at = boundaries[-1] if boundaries else 0
        if at < size // 3:
            spaces = [m.end() for m in re.finditer(r"\s+", window)]
            at = spaces[-1] if spaces else size
        yield text[:at]
        text = text[at:]
    if text:
        yield text


def valid_online_part(path):
    import math

    if not path.is_file():
        return False
    try:
        seconds = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            timeout=20, stderr=subprocess.PIPE,
        ).strip())
        return math.isfinite(seconds) and seconds > 0
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def online_speech(fragment, voice, destination, rate, pitch, volume):
    fragment = normalize_speech(fragment)
    if not speakable(fragment):
        raise ValueError("В фрагменте нет текста для озвучивания.")
    import edge_tts
    import hashlib
    import json
    import logging

    destination = Path(destination).resolve()
    signature = hashlib.sha256(json.dumps(
        [fragment, voice, rate, pitch, volume, ONLINE_CHUNK_CHARS], ensure_ascii=False,
    ).encode()).hexdigest()
    # The first four old MP3s remain 0-0..0-3; only the failing 0-4 gains subparts.
    folder = destination.parent / (destination.stem + ".online") / signature
    folder.mkdir(parents=True, exist_ok=True)
    parts = [part for part in online_parts(fragment) if speakable(part)]
    paths = [folder / f"{i}.mp3" for i in range(len(parts))]

    from .tts_control import online_slot, transient_error, RETRY_DELAYS

    async def synthesize():
        for i, (text, path) in enumerate(zip(parts, paths)):
            if valid_online_part(path):
                continue
            temp = path.with_suffix(".part")
            for attempt in range(3):
                try:
                    async with online_slot() as postpone:
                        try:
                            temp.unlink(missing_ok=True)
                            speech = edge_tts.Communicate(
                                text, voice, rate=rate, pitch=pitch, volume=volume,
                                connect_timeout=ONLINE_CONNECT_SECONDS,
                                receive_timeout=ONLINE_RECEIVE_SECONDS,
                                max_retries=0,
                                proxy=os.getenv("TTS_PROXY") or None,
                            )
                            await asyncio.wait_for(speech.save(str(temp)), timeout=ONLINE_REQUEST_SECONDS)
                            if not valid_online_part(temp):
                                raise ValueError("Онлайн-сервис вернул пустой или повреждённый MP3")
                            temp.replace(path)
                        except Exception as error:
                            if transient_error(error):
                                postpone(RETRY_DELAYS[attempt])
                            raise
                    break
                except Exception as error:
                    temp.unlink(missing_ok=True)
                    retry = transient_error(error) and attempt < 2
                    logging.getLogger(__name__).warning(
                        "Online subfragment %s/%s (%s chars), voice=%s, attempt=%s/3, retry=%s: %s",
                        i + 1, len(parts), len(text), voice, attempt + 1, retry, type(error).__name__,
                    )
                    if not retry:
                        raise

    asyncio.run(synthesize())
    if len(paths) == 1:
        shutil.copyfile(paths[0], destination)
    else:
        playlist = folder / "parts.list"
        playlist.write_text("".join("file '" + path.name + "'\n" for path in paths), encoding="utf-8")
        subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "1",
            "-i", str(playlist), "-c", "copy", "-f", "mp3", str(destination),
        ], check=True, capture_output=True, timeout=90)
    if not valid_online_part(destination):
        destination.unlink(missing_ok=True)
        raise ValueError("Не удалось собрать онлайн-аудиофрагмент")
