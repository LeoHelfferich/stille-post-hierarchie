"""SVG extraction, rendering, text similarity, word counts."""

from __future__ import annotations

import io
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

import cairosvg
from PIL import Image

from config import ITEM_SYNONYMS, SVG_SIZE


def extract_svg(text: str) -> str:
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:svg)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.lower().find("<svg")
    end = cleaned.lower().rfind("</svg>")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + len("</svg>")].strip()
    return cleaned


def try_fix_svg(svg: str) -> str:
    s = svg.strip()
    if "<svg" in s.lower() and "</svg>" not in s.lower():
        s = s + "\n</svg>"
    if "<" in s and not s.rstrip().endswith(">"):
        s = s.rsplit("<", 1)[0] + "\n</svg>"
    return s


def render_svg_to_png(svg: str, dest: Path, size: int = SVG_SIZE) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for candidate in (svg, try_fix_svg(svg)):
        try:
            png_bytes = cairosvg.svg2png(
                bytestring=candidate.encode("utf-8"),
                output_width=size,
                output_height=size,
                background_color="white",
            )
            Image.open(io.BytesIO(png_bytes)).convert("RGB").save(dest, "PNG")
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
    raise last_err or RuntimeError("SVG render failed")


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    for src, dst in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(src, dst)
    return text


def word_count(text: str) -> int:
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


def char_ngram_cosine(a: str, b: str, n: int = 3) -> float:
    def grams(s: str) -> Counter:
        s = re.sub(r"\s+", " ", fold(s))
        if len(s) < n:
            return Counter([s])
        return Counter(s[i : i + n] for i in range(len(s) - n + 1))

    ca, cb = grams(a), grams(b)
    if not ca or not cb:
        return 0.0
    keys = set(ca) | set(cb)
    dot = sum(ca[k] * cb[k] for k in keys)
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def text_item_coverage(briefing: str, item_ids: list[str]) -> dict[str, float]:
    hay = fold(briefing)
    out: dict[str, float] = {}
    for item_id in item_ids:
        syns = ITEM_SYNONYMS.get(item_id, [item_id])
        out[item_id] = 1.0 if any(fold(s) in hay for s in syns) else 0.0
    return out


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    ys = sorted(xs)
    mid = len(ys) // 2
    if len(ys) % 2:
        return ys[mid]
    return 0.5 * (ys[mid - 1] + ys[mid])
