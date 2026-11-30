#!/usr/bin/env python3
"""Fidelity vs level chart, calm style, fine lines."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from config import CONDITIONS  # noqa: E402
from util import mean, stdev  # noqa: E402

RESULTS = ROOT / "results"
OUT = ROOT / "charts"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = "#F8F7F2"
INK = "#1C1C1E"
MUTED = "#5A5A5F"
GRID = "#E4E1D8"

# calm, distinct, not neon
COLORS = {
    "plain": "#6B4F3A",       # warm brown
    "ask_above": "#3D6B75",   # muted teal
    "ask_source": "#1F6B4A",  # calm green
}
MARKERS = {"plain": "o", "ask_above": "s", "ask_source": "D"}


def main() -> int:
    rows = json.loads((RESULTS / "all_rows.json").read_text(encoding="utf-8"))
    font_manager.fontManager.addfont(FONT)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.edgecolor": GRID,
            "axes.labelcolor": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "text.color": INK,
            "figure.facecolor": BG,
            "axes.facecolor": BG,
            "savefig.facecolor": BG,
            "axes.linewidth": 0.6,
        }
    )

    series: dict[str, dict[int, list[float]]] = {c["id"]: defaultdict(list) for c in CONDITIONS}
    text_series: dict[str, dict[int, list[float]]] = {c["id"]: defaultdict(list) for c in CONDITIONS}
    for r in rows:
        if r["condition"] == "origin":
            continue
        if r.get("visual_fidelity") is not None:
            series[r["condition"]][int(r["level"])].append(float(r["visual_fidelity"]))
        if r.get("text_coverage_mean") is not None:
            text_series[r["condition"]][int(r["level"])].append(float(r["text_coverage_mean"]))

    labels = {c["id"]: c["label"] for c in CONDITIONS}

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 7.2), sharex=True, gridspec_kw={"hspace": 0.18})
    fig.patch.set_facecolor(BG)

    def plot_panel(ax, data, ylabel, title):
        for cond in CONDITIONS:
            cid = cond["id"]
            levels = sorted(data[cid].keys())
            if not levels:
                continue
            ys = [mean(data[cid][lv]) for lv in levels]
            sds = [stdev(data[cid][lv]) for lv in levels]
            lo = [max(0, y - s) for y, s in zip(ys, sds)]
            hi = [min(1, y + s) for y, s in zip(ys, sds)]
            color = COLORS[cid]
            ax.fill_between(levels, lo, hi, color=color, alpha=0.10, linewidth=0)
            ax.plot(
                levels,
                ys,
                color=color,
                linewidth=1.15,
                marker=MARKERS[cid],
                markersize=5.5,
                markerfacecolor=BG,
                markeredgewidth=1.15,
                label=labels[cid],
                zorder=3,
            )
            # slightly larger markers on 1,3,5,8
            focus = [lv for lv in levels if lv in (1, 3, 5, 8)]
            ax.plot(
                focus,
                [mean(data[cid][lv]) for lv in focus],
                linestyle="None",
                marker=MARKERS[cid],
                markersize=7,
                markerfacecolor=color,
                markeredgecolor=color,
                zorder=4,
            )
        ax.set_xlim(0.7, 8.3)
        ax.set_ylim(-0.03, 1.03)
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK, pad=8)
        ax.yaxis.set_major_locator(mticker.MultipleLocator(0.25))
        ax.xaxis.set_major_locator(mticker.MultipleLocator(1))
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.grid(axis="x", visible=False)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.tick_params(length=0)

    plot_panel(
        axes[0],
        series,
        "Visuelle Trefferquote",
        "Treue zum Originalmotiv, Ebene für Ebene",
    )
    plot_panel(
        axes[1],
        text_series,
        "Textabdeckung im Briefing",
        "Welche Pflicht-Elemente stehen noch im Text?",
    )
    axes[1].set_xlabel("Ebene")

    # one shared legend at the top
    handles, labs = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labs,
        loc="upper center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.98),
        fontsize=11,
    )
    fig.text(
        0.04,
        0.015,
        "Mittelwert über 3 Motive × 5 Seeds (n = 15 je Punkt). Band: ± 1 Standardabweichung.",
        fontsize=9,
        color=MUTED,
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "fidelity_vs_level.png"
    fig.savefig(path, dpi=180, bbox_inches="tight", pad_inches=0.25)
    path_pdf = OUT / "fidelity_vs_level.pdf"
    fig.savefig(path_pdf, bbox_inches="tight", pad_inches=0.25)
    print(path)
    print(path_pdf)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
