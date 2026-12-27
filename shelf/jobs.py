import asyncio
import html
import os
import re
import subprocess
from pathlib import Path
from django.conf import settings
from django.db import transaction
from .models import Variant, Notice
from .documents import plain
from .voices import PRESETS
from .translation import TranslationSession, translate


def permitted(job):
    book = job.edition.book
    if job.kind == "document":
        return book.status != "hidden" and job.owner_id == book.author_id
    return book.status == "published" and (
        book.allow_translation
        if job.kind == "translation"
        else book.allow_audio
        and (not job.options.get("translation") or book.allow_translation)
    )


def retry_transient(call):
    import time

    for attempt in range(3):
        try:
            return call()
        except (FileNotFoundError, ImportError):
            raise
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def chunks(text, size=3500):
    while len(text) > size:
        at = max(text.rfind(s, 0, size) for s in (". ", "! ", "? ", "\n"))
        if at < size // 3:
            at = text.rfind(" ", 0, size)
        at = at + 1 if at > 0 else size
        yield text[:at]
        text = text[at:]
    if text:
        yield text


def speech_parts(value):
    # A paragraph starting with a dash or a quotation mark is a spoken line.
    dialogue_number = 0
    for line in plain(value).splitlines():
        line = line.strip()
        if not line:
            continue
        dialogue = bool(re.match(r'^(?:[—–-]\s+|[«“"].+?[»”"])', line))
        for fragment in chunks(line):
            yield fragment, dialogue, dialogue_number
        if dialogue:
            dialogue_number += 1


def dialogue_voice(selected, number):
    pairs = {
        "ru-RU-DmitryNeural": "ru-RU-SvetlanaNeural",
        "ru-RU-SvetlanaNeural": "ru-RU-DmitryNeural",
        "en-US-GuyNeural": "en-US-JennyNeural",
        "en-US-JennyNeural": "en-US-GuyNeural",
        "en-US-ChristopherNeural": "en-US-AriaNeural",
        "en-US-AriaNeural": "en-US-ChristopherNeural",
        "local-en-slt": "local-en-rms",
        "local-en-rms": "local-en-slt",
        "local-ru-female": "local-ru-male",
        "local-ru-male": "local-ru-female",
    }
    return selected if number % 2 else pairs.get(selected, selected)


def render_audio(value, options, folder, index):
    from .audio_engine import preflight, local_speech, online_speech, fallback_voice, normalize_speech, speakable
    import hashlib
    import json

    preflight(options["voice"])
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    rate, pitch, volume = PRESETS[options["preset"]]
    pieces, actual_voices = [], set()
    fallback_used = False
    allow_fallback = options.get("allow_fallback", True)
    local_mode = allow_fallback and (folder / "local-fallback").exists()
    skipped = 0
    # Enumerate the ORIGINAL splitter output. Skipping a fragment never shifts old filenames.
    for n, (raw, dialogue, dialogue_number) in enumerate(speech_parts(value)):
        fragment = normalize_speech(raw)
        if not speakable(fragment):
            skipped += 1
            continue
        path = folder / f"{index}-{n}.mp3"
        metadata, source = path.with_suffix(".json"), path.with_suffix(".txt")
        voice = dialogue_voice(options["voice"], dialogue_number) if dialogue else options["voice"]
        signature = hashlib.sha256(json.dumps([fragment, voice, rate, pitch, volume], ensure_ascii=False).encode()).hexdigest()
        saved = {}
        try:
            saved = json.loads(metadata.read_text())
            if not isinstance(saved, dict):
                saved = {}
        except (OSError, ValueError):
            pass
        legacy_match = False
        if "signature" not in saved and source.exists():
            try:
                legacy_match = normalize_speech(source.read_text(encoding="utf-8")) == fragment
            except (OSError, UnicodeError):
                pass
        reusable = saved.get("signature") == signature or legacy_match
        if not allow_fallback and not voice.startswith("local-") and (saved.get("fallback") or saved.get("voice", voice).startswith("local-")):
            reusable = False
        if path.exists() and reusable:
            try:
                probe(path)
            except (OSError, subprocess.SubprocessError, ValueError):
                reusable = False
        else:
            reusable = False
        actual = saved.get("voice", voice)
        if not reusable:
            temp = path.with_suffix(".part")
            replacement = fallback_voice(voice)
            actual = voice
            stage = "синтез"
            source.write_text(fragment, encoding="utf-8")

            def attempt(engine, selected):
                for retry in range(1 if engine == "online" else 2):
                    try:
                        temp.unlink(missing_ok=True)
                        if engine == "local":
                            local_speech(fragment, selected, temp, rate, volume)
                        else:
                            online_speech(fragment, selected, temp, rate, pitch, volume)
                        probe(temp)
                        return
                    except (ImportError, FileNotFoundError):
                        raise
                    except Exception:
                        if engine == "online" or retry:
                            raise

            try:
                if voice.startswith("local-"):
                    stage = "локальный синтез"
                    attempt("local", voice)
                else:
                    try:
                        stage = "онлайн-синтез"
                        if local_mode and replacement:
                            raise ConnectionError("Use local fallback")
                        attempt("online", voice)
                    except Exception as online_error:
                        import logging
                        logging.getLogger(__name__).warning("Online TTS failed (%s)", type(online_error).__name__, exc_info=True)
                        if not allow_fallback:
                            from .tts_control import transient_error
                            if transient_error(online_error):
                                raise ValueError("Сервис прервал ответ после повторов с паузами. Готовые части сохранены. Повторите позже; при повторном сбое проверьте другую сеть.") from online_error
                            raise ValueError(f"Нейронный голос недоступен ({type(online_error).__name__}). Локальная замена выключена. Проверьте лог worker.") from online_error
                        if not replacement:
                            raise ValueError("Онлайн-голос недоступен; установите espeak-ng для резервной озвучки.")
                        stage = "резервный синтез"
                        actual = replacement
                        attempt("local", replacement)
                        local_mode = True
                        (folder / "local-fallback").touch()
                temp.replace(path)
            except Exception as exc:
                import logging
                logging.getLogger(__name__).exception("Audio chapter=%s fragment=%s stage=%s", index + 1, n + 1, stage)
                temp.unlink(missing_ok=True)
                reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                raise ValueError(f"Глава {index + 1}, фрагмент {n + 1}: {stage} — {reason}. Готовые фрагменты сохранены; повторите задачу.") from exc
            saved = {"voice": actual, "fallback": actual != voice}
        saved["signature"] = signature
        metadata.write_text(json.dumps(saved), encoding="utf-8")
        actual_voices.add(actual)
        fallback_used = fallback_used or saved.get("fallback", False)
        pieces.append(path)
    if not pieces:
        raise ValueError("В главе нет текста для озвучивания.")
    joined = folder / f"{index}.list"
    joined.write_text("".join("file '" + p.name + "'\n" for p in pieces))
    out = folder / f"{index}.mp3"
    temp_out = folder / f"{index}.joining.mp3"
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "1",
                        "-i", str(joined), "-c", "copy", str(temp_out)], check=True, timeout=180, capture_output=True)
        duration = probe(temp_out)
        temp_out.replace(out)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        temp_out.unlink(missing_ok=True)
        raise ValueError(f"Глава {index + 1}: не удалось собрать MP3 ({type(exc).__name__}). Фрагменты сохранены для повтора.") from exc
    return {"file": out.name, "duration": duration, "voices_used": sorted(actual_voices),
            "fallback": fallback_used, "skipped_fragments": skipped, "audio_revision": 4}


def probe(path):
    import math

    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(path),
            ],
            timeout=20, stderr=subprocess.PIPE,
        ).strip()
    )
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Аудиофрагмент пуст или повреждён")
    return duration


def process(job_id):
    # Kernel lock also releases when a local worker is killed.
    import fcntl

    folder = Path(settings.MEDIA_ROOT) / "variants" / str(job_id)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        job = Variant.objects.select_related("edition__book").get(pk=job_id)
        if job.status not in ("pending", "processing"):
            return
        try:
            if not permitted(job):
                raise PermissionError()
            job.status = "processing"
            job.attempts += 1
            job.save(update_fields=["status", "attempts", "touched"])
            if job.kind == "document":
                from .imports import import_work

                import_work(job, folder)
                return
            chapters = job.edition.chapters
            if job.options.get("translation"):
                chapters = Variant.objects.get(
                    pk=job.options["translation"],
                    edition=job.edition,
                    status="completed",
                    kind="translation",
                ).result
            session = TranslationSession() if job.kind == "translation" else None
            for i, ch in enumerate(chapters):
                if i < len(job.result):
                    if job.kind != "audio":
                        continue
                    try:
                        probe(folder / job.result[i]["file"])
                        continue
                    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
                        job.result = job.result[:i]
                        job.save(update_fields=["result", "touched"])
                job.refresh_from_db()
                if job.status == "cancelled" or not permitted(job):
                    raise PermissionError()
                part = {"id": ch["id"], "title": ch["title"]}
                if job.kind == "translation":
                    part["html"] = translate(
                        ch["html"],
                        job.edition.language,
                        job.options["language"],
                        folder, session,
                    )
                    part["title"] = html.unescape(
                        translate(
                            html.escape(ch["title"]),
                            job.edition.language,
                            job.options["language"],
                            folder, session,
                        )
                    )
                else:
                    from .audio_engine import speakable
                    value = ch["html"] if speakable(plain(ch["html"])) else html.escape(ch["title"])
                    part.update(render_audio(value, job.options, folder, i))
                job.result.append(part)
                job.progress = round(100 * (i + 1) / len(chapters))
                job.save(update_fields=["result", "progress", "touched"])
            job.refresh_from_db()
            if job.status == "cancelled" or not permitted(job):
                raise PermissionError()
            job.status = "completed"
            job.error = ""
        except ValueError as exc:
            job.status = "failed"
            job.error = str(exc)[:220]
        except PermissionError:
            job.status = "cancelled"
            job.error = "Permission revoked"
        except (ImportError, FileNotFoundError) as e:
            job.status = "failed"
            job.error = "Install optional dependencies: " + str(
                getattr(e, "name", None) or getattr(e, "filename", None)
            )
        except Exception:
            import logging

            logging.getLogger(__name__).exception("Generation failed")
            job.status = "failed"
            job.error = (
                "Provider or audio processing unavailable. Check worker logs and retry."
            )
        job.save(update_fields=["status", "error", "touched"])
        Notice.objects.create(
            user=job.owner, book=job.edition.book, message=job.kind + " · " + job.status
        )


def enqueue(job):
    if os.getenv("CELERY_BROKER_URL"):
        from .tasks import generate

        transaction.on_commit(
            lambda: generate.apply_async(
                args=[str(job.pk)],
                queue="tts" if job.kind == "audio" else "translation",
            )
        )
