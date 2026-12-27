import struct
import uuid
import zlib
from io import BytesIO
from django.conf import settings


def save_cover(upload):
    if not upload or upload.size > 5_000_000:
        raise ValueError("Image limit 5 MB")
    folder = settings.MEDIA_ROOT / "covers"
    folder.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image
    except ImportError:
        # The browser re-encodes covers as PNG. Copy only image data chunks.
        data = upload.read()
        signature = b"\x89PNG\r\n\x1a\n"
        if not data.startswith(signature):
            raise ValueError("PNG required without Pillow")
        out = bytearray(signature)
        pos = 8
        while pos < len(data):
            n = struct.unpack(">I", data[pos : pos + 4])[0]
            key = data[pos + 4 : pos + 8]
            body = data[pos + 8 : pos + 8 + n]
            raw = data[pos : pos + 12 + n]
            if len(raw) != n + 12 or zlib.crc32(key + body) != int.from_bytes(
                raw[-4:], "big"
            ):
                raise ValueError("Invalid PNG")
            if pos == 8:
                if key != b"IHDR" or n != 13:
                    raise ValueError("Missing header")
                w, h = struct.unpack(">II", body[:8])
                if not (0 < w <= 2048 and 0 < h <= 2048):
                    raise ValueError("Cover is too large")
            if key in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
                out.extend(raw)
            pos += 12 + n
            if key == b"IEND":
                name = str(uuid.uuid4()) + ".png"
                (folder / name).write_bytes(out)
                return name
        raise ValueError("Incomplete PNG")
    im = Image.open(upload)
    if im.width * im.height > 16_000_000:
        raise ValueError("Image is too large")
    im.thumbnail((720, 960))
    name = str(uuid.uuid4()) + ".jpg"
    im.convert("RGB").save(folder / name)
    return name
