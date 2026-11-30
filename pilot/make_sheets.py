#!/usr/bin/env python3
"""Build contact sheets from pilot renderings."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # result files store paths relative to this folder
sys.path.insert(0, str(ROOT))

from config import CONCEPTS, CONTACT_TILE, DEPTHS  # noqa: E402

RESULTS = ROOT / "results"
OUT = ROOT / "contact_sheets"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (248, 247, 242)
INK = (28, 28, 30)
MUTED = (90, 90, 95)
LINE = (220, 218, 210)
WHITE = (255, 255, 255)
ACCENT = (20, 80, 70)
BAD = (140, 40, 40)
OK = (20, 90, 55)
MISSING = (230, 228, 222)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REG
    return ImageFont.truetype(path, size)


def load_state() -> dict:
    return json.loads((RESULTS / "state.json").read_text(encoding="utf-8"))


def draw_key(concept: str, seed: int, condition: str, level: int) -> str:
    if condition == "origin" or level == 0:
        return f"{concept}|{seed}|origin|L0"
    return f"{concept}|{seed}|{condition}|L{level}"


def fidelity(state: dict, key: str) -> float | None:
    j = state.get("judgements", {}).get(key) or {}
    val = j.get("fidelity")
    return float(val) if val is not None else None


def load_tile(state: dict, key: str, size: int) -> Image.Image:
    rec = state.get("drawings", {}).get(key) or {}
    path = rec.get("png")
    if path and Path(path).exists():
        im = Image.open(path).convert("RGB")
        return im.resize((size, size), Image.Resampling.LANCZOS)
    im = Image.new("RGB", (size, size), MISSING)
    d = ImageDraw.Draw(im)
    d.text((16, size // 2 - 10), "kein Bild", font=font(22), fill=MUTED)
    return im


def score_color(val: float | None) -> tuple[int, int, int]:
    if val is None:
        return MUTED
    if val >= 0.75:
        return OK
    if val >= 0.4:
        return (140, 90, 20)
    return BAD


def paste_card(
    canvas: Image.Image,
    tile: Image.Image,
    xy: tuple[int, int],
    caption: str,
    score: float | None,
    tile_size: int,
) -> None:
    x, y = xy
    draw = ImageDraw.Draw(canvas)
    # shadow
    draw.rectangle((x + 3, y + 3, x + tile_size + 3, y + tile_size + 28), fill=(230, 228, 220))
    canvas.paste(tile, (x, y))
    draw.rectangle((x, y, x + tile_size - 1, y + tile_size - 1), outline=LINE, width=1)
    label = caption
    if score is not None:
        label = f"{caption}  ·  {score:.0%}"
    draw.text((x + 4, y + tile_size + 6), label, font=font(16), fill=score_color(score))


def measure(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont) -> tuple[int, int]:
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0], b[3] - b[1]


def sheet_concept_seed(state: dict, concept: dict, seed: int, tile: int = CONTACT_TILE) -> Path:
    """Two rows (plain / askback), columns: original + depths 1,3,5,8."""
    cols_spec = [("origin", 0, "Original")] + [(None, d, f"Ebene {d}") for d in DEPTHS]
    n_cols = len(cols_spec)
    pad = 28
    header_h = 110
    footer_h = 36
    gap_x = 16
    gap_y = 64
    caption_h = 30
    row_h = tile + caption_h
    width = pad * 2 + n_cols * tile + (n_cols - 1) * gap_x
    height = header_h + 2 * row_h + gap_y + footer_h + pad
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    title = f"Stille Post durch die Hierarchie  ·  {concept['title']}  ·  Seed {seed}"
    draw.text((pad, 24), title, font=font(26, bold=True), fill=INK)
    subtitle = concept["concept"]
    # wrap subtitle if needed
    max_w = width - 2 * pad
    if measure(draw, subtitle, font(16))[0] > max_w:
        # simple wrap
        words = subtitle.split()
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if measure(draw, trial, font(16))[0] <= max_w:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        subtitle = "\n".join(lines[:2])
    draw.multiline_text((pad, 62), subtitle, font=font(16), fill=MUTED, spacing=4)

    rows = [
        ("plain", "ohne Rückfrage"),
        ("askback", "mit einer Rückfrage"),
    ]
    y = header_h
    for cond, row_label in rows:
        draw.text((pad, y - 28), row_label, font=font(18, bold=True), fill=ACCENT)
        x = pad
        for cond_override, level, cap in cols_spec:
            use_cond = cond_override or cond
            key = draw_key(concept["id"], seed, use_cond, level)
            tile_im = load_tile(state, key, tile)
            sc = fidelity(state, key)
            paste_card(canvas, tile_im, (x, y), cap, sc, tile)
            x += tile + gap_x
        y += row_h + gap_y

    draw.text(
        (pad, height - footer_h),
        "Zahl unter dem Bild: visuelle Trefferquote der Pflicht-Elemente (Modell-Jury).",
        font=font(13),
        fill=MUTED,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"finals_{concept['id']}_seed{seed}.png"
    canvas.save(path, "PNG")
    return path


def sheet_morph(state: dict, concept: dict, seed: int, tile: int = 220) -> Path:
    """All 8 briefing levels, two condition rows, plus original at left."""
    levels = [1, 2, 3, 4, 5, 6, 7, 8]
    col_specs = [("origin", 0, "Original")] + [("chain", lv, f"E{lv}") for lv in levels]
    n_cols = len(col_specs)
    pad = 24
    header_h = 96
    footer_h = 32
    gap_x = 10
    gap_y = 56
    caption_h = 28
    row_h = tile + caption_h
    width = pad * 2 + n_cols * tile + (n_cols - 1) * gap_x
    height = header_h + 2 * row_h + gap_y + footer_h + pad
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 20),
        f"Die Ente Ebene für Ebene  ·  {concept['title']}  ·  Seed {seed}"
        if concept["id"] == "ente"
        else f"Motiv Ebene für Ebene  ·  {concept['title']}  ·  Seed {seed}",
        font=font(24, bold=True),
        fill=INK,
    )
    draw.text((pad, 56), concept["concept"], font=font(15), fill=MUTED)

    rows = [("plain", "ohne Rückfrage"), ("askback", "mit einer Rückfrage")]
    y = header_h
    for cond, row_label in rows:
        draw.text((pad, y - 26), row_label, font=font(16, bold=True), fill=ACCENT)
        x = pad
        for kind, level, cap in col_specs:
            use_cond = "origin" if kind == "origin" else cond
            key = draw_key(concept["id"], seed, use_cond, level)
            tile_im = load_tile(state, key, tile)
            sc = fidelity(state, key)
            paste_card(canvas, tile_im, (x, y), cap, sc, tile)
            x += tile + gap_x
        y += row_h + gap_y

    draw.text(
        (pad, height - footer_h),
        "Jede Kachel ist das Briefing dieser Ebene, gezeichnet vom gleichen Entwickler-Agenten.",
        font=font(13),
        fill=MUTED,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"morph_{concept['id']}_seed{seed}.png"
    canvas.save(path, "PNG")
    return path


def sheet_overview(state: dict, seed: int, tile: int = 200) -> Path:
    """All concepts stacked: 6 rows (3 concepts × 2 conditions), cols origin+1,3,5,8."""
    cols = [("origin", 0, "Original")] + [(None, d, f"Ebene {d}") for d in DEPTHS]
    n_cols = len(cols)
    pad = 28
    header_h = 90
    gap_x = 12
    gap_y = 52
    caption_h = 26
    row_h = tile + caption_h
    n_rows = len(CONCEPTS) * 2
    width = pad * 2 + n_cols * tile + (n_cols - 1) * gap_x + 210
    height = header_h + n_rows * row_h + (n_rows - 1) * (gap_y - 20) + 48
    # tighten vertical a bit
    row_step = row_h + 36
    height = header_h + n_rows * row_step + 20
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 22), f"Stille Post  ·  Übersicht  ·  Seed {seed}", font=font(28, bold=True), fill=INK)
    draw.text(
        (pad, 58),
        "Zeilen: Motiv × Bedingung. Spalten: Originalkonzept und Briefings nach 1, 3, 5 und 8 Ebenen.",
        font=font(15),
        fill=MUTED,
    )
    label_w = 210
    y = header_h
    for concept in CONCEPTS:
        for cond, cond_label in (("plain", "ohne Rückfrage"), ("askback", "mit Rückfrage")):
            draw.text((pad, y + tile // 2 - 28), concept["title"], font=font(16, bold=True), fill=INK)
            draw.text((pad, y + tile // 2 - 6), cond_label, font=font(14), fill=ACCENT)
            x = pad + label_w
            for cond_override, level, cap in cols:
                use_cond = cond_override or cond
                key = draw_key(concept["id"], seed, use_cond, level)
                tile_im = load_tile(state, key, tile)
                sc = fidelity(state, key)
                paste_card(canvas, tile_im, (x, y), cap, sc, tile)
                x += tile + gap_x
            y += row_step
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"overview_seed{seed}.png"
    canvas.save(path, "PNG")
    return path


def main() -> int:
    if not (RESULTS / "state.json").exists():
        print("no results/state.json yet", file=sys.stderr)
        return 1
    state = load_state()
    paths = []
    for concept in CONCEPTS:
        for seed in (1, 2):
            paths.append(sheet_concept_seed(state, concept, seed))
            paths.append(sheet_morph(state, concept, seed))
    for seed in (1, 2):
        paths.append(sheet_overview(state, seed))
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
