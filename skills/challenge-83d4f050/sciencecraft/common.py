"""Portable IO, font measurement and provenance helpers."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache

from PIL import ImageFont


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        stream.write(data)
        temporary = stream.name
    os.replace(temporary, path)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_path(base, value):
    target = Path(value)
    return target if target.is_absolute() else Path(base) / target


def finite(value, name):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def font_path(requested=None, text=""):
    if requested and Path(requested).is_file():
        return str(requested)
    cjk = bool(re.search(r"[\u2e80-\u9fff]", text))
    candidates = (["C:/Windows/Fonts/msyh.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"] if cjk else [])
    candidates += ["C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    fc = shutil.which("fc-match")
    if fc:
        result = subprocess.run([fc, "-f", "%{file}", "sans-serif:lang=zh" if cjk else "sans-serif"], capture_output=True, text=True)
        if result.returncode == 0 and Path(result.stdout).is_file():
            return result.stdout
    return None


@lru_cache(maxsize=128)
def _face(location,size):
    return ImageFont.truetype(location,size) if location else ImageFont.load_default(size=size)


@lru_cache(maxsize=32768)
def measure(text, size, font=None):
    location = font_path(font, text)
    face = _face(location,max(1,round(size)))
    return face.getlength(text)


def wrap(text, width, size, font=None):
    """Preserve text while wrapping using measured glyph advances, including CJK."""
    lines = []
    for paragraph in str(text).split("\n"):
        current = ""
        tokens = re.findall(r"[\u2e80-\u9fff]|[^\s\u2e80-\u9fff]+|[ \t]+", paragraph)
        for token in tokens:
            if current and measure(current + token, size, font) > width:
                lines.append(current.rstrip())
                current = ""
            for char in token:
                if current and measure(current + char, size, font) > width:
                    lines.append(current.rstrip())
                    current = ""
                current += char
        lines.append(current.rstrip())
    return lines or [""]


def xml_id(value):
    return "id-" + str(value).encode("utf-8").hex()


def provenance(items):
    return [{"id": item["id"], "sources": item.get("sources", []), "uncertainty": item.get("uncertainty")} for item in items]


def overlaps(a, b, gap=0):
    return a[0] < b[0] + b[2] + gap and a[0] + a[2] + gap > b[0] and a[1] < b[1] + b[3] + gap and a[1] + a[3] + gap > b[1]
