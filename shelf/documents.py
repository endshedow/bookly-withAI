import html
import io
import posixpath
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET
from urllib.parse import urlsplit, unquote


class Cleaner(HTMLParser):
    allowed = set(
        "p br h1 h2 h3 h4 ul ol li blockquote strong b em i u s code pre hr table thead tbody tr th td a img".split()
    )

    def __init__(self):
        super().__init__()
        self.parts = []
        self.text = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if self.skip or tag not in self.allowed:
            return
        attr = ""
        if tag in ("a", "img"):
            key = "href" if tag == "a" else "src"
            url = dict(attrs).get(key) or ""
            try:
                scheme = urlsplit(url).scheme
            except ValueError:
                scheme = ""
            if scheme in ("http", "https"):
                attr = " " + key + '="' + html.escape(url, quote=True) + '"'
        self.parts.append("<" + tag + attr + ">")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        elif not self.skip and tag in self.allowed and tag not in ("br", "hr", "img"):
            self.parts.append("</" + tag + ">")
        if tag in ("p", "h1", "h2", "h3", "li", "div", "blockquote", "section"):
            self.text.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(html.escape(data))
            self.text.append(data)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def clean(value):
    p = Cleaner()
    p.feed(value)
    return "".join(p.parts)


def plain(value):
    p = Cleaner()
    p.feed(value)
    return "".join(p.text).strip()


def chapter(title, body):
    return dict(
        id=str(uuid.uuid4()),
        title=title[:180],
        html="".join(
            "<p>" + html.escape(p) + "</p>" for p in body.splitlines() if p.strip()
        ),
    )


def split_text(value):
    result = []
    title = "Текст"
    lines = []
    for line in value.splitlines():
        if (
            re.match(
                r"^(?:#{1,3}\s+|(?:глава|chapter|part|часть)\s+\S+|(?:пролог|эпилог|prologue|epilogue)\s*$)",
                line.strip(),
                re.I,
            )
            and len(line) < 180
        ):
            if any(s.strip() for s in lines):
                result.append(chapter(title, "\n".join(lines)))
            title = line.strip().lstrip("# ").strip()
            lines = []
        else:
            lines.append(line)
    if any(s.strip() for s in lines):
        result.append(chapter(title, "\n".join(lines)))
    return result


def xml(raw):
    if b"<!ENTITY" in raw.upper() or len(raw) > 24_000_000:
        raise ValueError("Unsafe XML")
    return ET.fromstring(raw)


def extract(upload):
    if upload.size > 50 * 1024**2:
        raise ValueError("Limit: 50 MB")
    ext = Path(upload.name).suffix.lower()
    raw = upload.read()
    if ext in (".txt", ".md", ".html", ".htm", ".fb2"):
        if b"\0" in raw[:2048]:
            raise ValueError("Expected a text file")
        try:
            body = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            body = raw.decode("cp1251")
        if ext == ".fb2":
            root = xml(raw)
            body = "\n".join(
                "".join(n.itertext()) for n in root.findall(".//{*}body//{*}p")
            )
        if ext in (".htm", ".html"):
            body = plain(re.sub(r"<h[1-6]\b[^>]*>", r"\n# ", body, flags=re.I))
    elif ext in (".docx", ".epub", ".odt"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if (
                len(z.infolist()) > 4000
                or sum(f.file_size for f in z.infolist()) > 80 * 1024**2
            ):
                raise ValueError("Archive exceeds document limits")
            if ext == ".epub":
                package = (
                    xml(z.read("META-INF/container.xml"))
                    .find(".//{*}rootfile")
                    .attrib["full-path"]
                )
                opf = xml(z.read(package))
                items = {
                    n.get("id"): n.get("href")
                    for n in opf.findall(".//{*}manifest/{*}item")
                }
                parts = []
                for node in opf.findall(".//{*}spine/{*}itemref"):
                    name = posixpath.normpath(
                        posixpath.join(
                            posixpath.dirname(package),
                            unquote(items[node.get("idref")]),
                        )
                    )
                    page = xml(z.read(name))
                    h = next(
                        (
                            n
                            for n in page.iter()
                            if n.tag.split("}")[-1] in ("h1", "h2", "title")
                            and "".join(n.itertext()).strip()
                        ),
                        None,
                    )
                    content = "\n".join(
                        "".join(n.itertext()).strip()
                        for n in page.iter()
                        if n.tag.split("}")[-1] in ("p", "li", "blockquote")
                    )
                    if content.strip():
                        parts.append(
                            chapter(
                                (
                                    "".join(h.itertext())
                                    if h is not None
                                    else str(len(parts) + 1)
                                ),
                                content,
                            )
                        )
                return parts
            root = xml(z.read("word/document.xml" if ext == ".docx" else "content.xml"))
            rows = []
            for n in root.iter():
                if n.tag.split("}")[-1] not in ("p", "h"):
                    continue
                style = n.find(".//{*}pStyle")
                heading = n.tag.endswith("}h") or (
                    style is not None
                    and any("heading" in v.lower() for v in style.attrib.values())
                )
                rows.append(("# " if heading else "") + "".join(n.itertext()))
            body = "\n".join(rows)
    elif ext in (".pdf", ".rtf", ".mobi", ".azw3", ".doc"):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / ("input" + ext)
            src.write_bytes(raw)
            dest = Path(d) / "output.txt"
            cmd = (
                ["pdftotext", "-layout", str(src), str(dest)]
                if ext == ".pdf"
                else ["ebook-convert", str(src), str(dest)]
            )
            if not shutil.which(cmd[0]):
                raise ValueError("Install " + cmd[0] + " for this format")
            subprocess.run(
                cmd,
                timeout=90,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if dest.stat().st_size > 8_000_000:
                raise ValueError("Text is too long")
            body = dest.read_text()
    else:
        raise ValueError("Unsupported format")
    if len(body) > 2_000_000:
        raise ValueError("Limit: 2 million characters")
    return split_text(body)
