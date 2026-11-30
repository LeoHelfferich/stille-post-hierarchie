#!/usr/bin/env python3
"""Contact sheets for run 2: three condition rows."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # result files store paths relative to this folder
sys.path.insert(0, str(ROOT))

from config import CONCEPTS, CONTACT_TILE, DEPTHS, CONDITIONS, SEEDS  # noqa: E402

RESULTS = ROOT / "results"
OUT = ROOT / "contact_sheets"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (248, 247, 242)
INK = (28, 28, 30)
MUTED = (90, 90, 95)
LINE = (220, 218, 210)
ACCENT = (20, 80, 70)
BAD = (140, 40, 40)
OK = (20, 90, 55)
WARN = (140, 90, 20)
MISSING = (230, 228, 222)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def load_state() -> dict:
    return json.loads((RESULTS / "state.json").read_text(encoding="utf-8"))


def draw_key(concept: str, seed: int, condition: str, level: int) -> str:
    if condition == "origin" or level == 0:
        return f"{concept}|{seed}|origin|L0"
    return f"{concept}|{seed}|{condition}|L{level}"


def fidelity(state: dict, key: str) -> float | None:
    val = (state.get("judgements", {}).get(key) or {}).get("fidelity")
    return float(val) if val is not None else None


def load_tile(state: dict, key: str, size: int) -> Image.Image:
    rec = state.get("drawings", {}).get(key) or {}
    path = rec.get("png")
    if path and Path(path).exists():
        return Image.open(path).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    im = Image.new("RGB", (size, size), MISSING)
    ImageDraw.Draw(im).text((16, size // 2 - 10), "kein Bild", font=font(20), fill=MUTED)
    return im


def score_color(val: float | None) -> tuple[int, int, int]:
    if val is None:
        return MUTED
    if val >= 0.75:
        return OK
    if val >= 0.4:
        return WARN
    return BAD


def paste_card(canvas, tile, xy, caption, score, tile_size) -> None:
    x, y = xy
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((x + 3, y + 3, x + tile_size + 3, y + tile_size + 26), fill=(230, 228, 220))
    canvas.paste(tile, (x, y))
    draw.rectangle((x, y, x + tile_size - 1, y + tile_size - 1), outline=LINE, width=1)
    label = caption if score is None else f"{caption}  ·  {score:.0%}"
    draw.text((x + 4, y + tile_size + 5), label, font=font(14), fill=score_color(score))


def sheet_morph(state: dict, concept: dict, seed: int, tile: int = 200) -> Path:
    # Only measured depths (budget skipped even levels 2,4,6,7).
    levels = list(DEPTHS)
    col_specs = [("origin", 0, "Original")] + [("chain", lv, f"E{lv}") for lv in levels]
    n_cols = len(col_specs)
    n_rows = len(CONDITIONS)
    pad, header_h, footer_h = 24, 96, 32
    gap_x, gap_y, caption_h = 8, 50, 24
    row_h = tile + caption_h
    width = pad * 2 + n_cols * tile + (n_cols - 1) * gap_x
    height = header_h + n_rows * row_h + (n_rows - 1) * gap_y + footer_h + pad
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 18), f"Stille Post  ·  {concept['title']}  ·  Seed {seed}", font=font(24, bold=True), fill=INK)
    draw.text((pad, 54), concept["concept"], font=font(14), fill=MUTED)

    y = header_h
    for cond in CONDITIONS:
        draw.text((pad, y - 24), cond["label"], font=font(15, bold=True), fill=ACCENT)
        x = pad
        for kind, level, cap in col_specs:
            use_cond = "origin" if kind == "origin" else cond["id"]
            key = draw_key(concept["id"], seed, use_cond, level)
            paste_card(canvas, load_tile(state, key, tile), (x, y), cap, fidelity(state, key), tile)
            x += tile + gap_x
        y += row_h + gap_y

    draw.text(
        (pad, height - footer_h),
        "Jede Kachel ist das Briefing dieser Ebene, gezeichnet vom gleichen, wörtlichen Zeichner-Agenten. Ebenen 2, 4, 6 und 7 fehlen wegen der Kostengrenze.",
        font=font(12),
        fill=MUTED,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"morph_{concept['id']}_seed{seed}.png"
    canvas.save(path, "PNG")
    return path


def sheet_finals(state: dict, concept: dict, seed: int, tile: int = CONTACT_TILE) -> Path:
    cols = [("origin", 0, "Original")] + [(None, d, f"Ebene {d}") for d in DEPTHS]
    n_cols, n_rows = len(cols), len(CONDITIONS)
    pad, header_h, footer_h = 24, 100, 32
    gap_x, gap_y, caption_h = 14, 56, 26
    row_h = tile + caption_h
    width = pad * 2 + n_cols * tile + (n_cols - 1) * gap_x
    height = header_h + n_rows * row_h + (n_rows - 1) * gap_y + footer_h + pad
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 18), f"Stille Post  ·  {concept['title']}  ·  Seed {seed}", font=font(24, bold=True), fill=INK)
    draw.text((pad, 56), concept["concept"], font=font(15), fill=MUTED)
    y = header_h
    for cond in CONDITIONS:
        draw.text((pad, y - 26), cond["label"], font=font(16, bold=True), fill=ACCENT)
        x = pad
        for cond_override, level, cap in cols:
            use_cond = cond_override or cond["id"]
            key = draw_key(concept["id"], seed, use_cond, level)
            paste_card(canvas, load_tile(state, key, tile), (x, y), cap, fidelity(state, key), tile)
            x += tile + gap_x
        y += row_h + gap_y
    draw.text((pad, height - footer_h), "Zahl: visuelle Trefferquote der Pflicht-Elemente (Modell-Jury).", font=font(12), fill=MUTED)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"finals_{concept['id']}_seed{seed}.png"
    canvas.save(path, "PNG")
    return path


def sheet_l8_grid(state: dict, concept: dict, tile: int = 200) -> Path:
    """Rows = conditions, columns = original + five seeds at level 8."""
    n_cols = 1 + len(SEEDS)
    n_rows = len(CONDITIONS)
    pad, header_h, footer_h = 24, 90, 32
    gap_x, gap_y, caption_h = 10, 48, 24
    label_w = 0
    row_h = tile + caption_h
    width = pad * 2 + 200 + n_cols * tile + (n_cols - 1) * gap_x
    height = header_h + n_rows * row_h + (n_rows - 1) * gap_y + footer_h + pad
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 18), f"Ebene 8 über alle Seeds  ·  {concept['title']}", font=font(24, bold=True), fill=INK)
    draw.text((pad, 54), "Links das Originalkonzept (Seed 1 als Decke), dann das Endbild jedes Seeds.", font=font(14), fill=MUTED)
    y = header_h
    for cond in CONDITIONS:
        draw.text((pad, y + tile // 2 - 18), cond["label"], font=font(15, bold=True), fill=ACCENT)
        x = pad + 200
        # origin from seed 1 as reference
        key0 = draw_key(concept["id"], 1, "origin", 0)
        paste_card(canvas, load_tile(state, key0, tile), (x, y), "Original", fidelity(state, key0), tile)
        x += tile + gap_x
        for seed in SEEDS:
            key = draw_key(concept["id"], seed, cond["id"], 8)
            paste_card(canvas, load_tile(state, key, tile), (x, y), f"S{seed}", fidelity(state, key), tile)
            x += tile + gap_x
        y += row_h + gap_y
    draw.text((pad, height - footer_h), "Gleiche Quelle, fünf unabhängige Ketten. So sieht man, ob der Effekt robust ist.", font=font(12), fill=MUTED)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"l8_grid_{concept['id']}.png"
    canvas.save(path, "PNG")
    return path


def main() -> int:
    if not (RESULTS / "state.json").exists():
        print("no results/state.json yet", file=sys.stderr)
        return 1
    state = load_state()
    paths = []
    for concept in CONCEPTS:
        paths.append(sheet_l8_grid(state, concept))
        for seed in SEEDS:
            paths.append(sheet_finals(state, concept, seed))
            paths.append(sheet_morph(state, concept, seed))
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
