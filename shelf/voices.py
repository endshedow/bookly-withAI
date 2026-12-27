VOICES = {
    "ru-RU-DmitryNeural": "ru",
    "ru-RU-SvetlanaNeural": "ru",
    "en-US-GuyNeural": "en",
    "en-US-JennyNeural": "en",
    "en-US-ChristopherNeural": "en",
    "en-US-AriaNeural": "en",
}
VOICES.update(
    {
        "local-en-slt": "en",
        "local-en-rms": "en",
        "local-ru-female": "ru",
        "local-ru-male": "ru",
    }
)
PRESETS = {
    "neutral": ("+0%", "+0Hz", "+0%"),
    "calm": ("-10%", "-3Hz", "-5%"),
    "dramatic": ("-8%", "-5Hz", "+5%"),
    "energetic": ("+15%", "+5Hz", "+10%"),
    "sad": ("-15%", "-8Hz", "-10%"),
    "mystery": ("-12%", "-6Hz", "-5%"),
    "happy": ("+10%", "+8Hz", "+5%"),
}


def catalog():
    from .models import Voice, NarrationPreset

    muted = set(Voice.objects.filter(enabled=False).values_list("name", flat=True))
    inactive = set(
        NarrationPreset.objects.filter(enabled=False).values_list("name", flat=True)
    )
    from .audio_engine import capabilities
    caps = capabilities()
    if not caps["espeak"]:
        muted.update(["local-ru-female", "local-ru-male"])
    if not (caps["flite"] or caps["espeak"]):
        muted.update(["local-en-slt", "local-en-rms"])
    if not (caps["ffmpeg"] and caps["ffprobe"]):
        muted.update(VOICES)
    return (
        {k: v for k, v in VOICES.items() if k not in muted},
        {k: v for k, v in PRESETS.items() if k not in inactive},
    )
