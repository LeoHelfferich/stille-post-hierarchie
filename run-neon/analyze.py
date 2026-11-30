#!/usr/bin/env python3
"""Compare run2 (grok-4.7) and run-neon (gemini-4-neon-medium). Judge in both: grok-4.7."""
import json, re, sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RUNS = {"grok": BASE / "run2", "neon": BASE / "run-neon"}
OUT = BASE / "run-neon" / "analysis"
OUT.mkdir(exist_ok=True)
CONDS = ["plain", "ask_above", "ask_source"]
LEVELS = [1, 3, 5, 8]
DONT_KNOW = re.compile(r"(weiß ich nicht|weiss ich nicht|nicht bekannt|keine (weiteren |genaueren |näheren |zusätzlichen )?(informationen|details|angaben|vorgaben)|liegt mir nicht vor|liegen mir nicht vor|kann ich nicht sagen|nicht festgelegt|nicht spezifiziert|nicht definiert|nicht vorgegeben|weiß nicht|unklar|habe ich nicht|nicht erwähnt|nicht genannt|nicht enthalten|keine angabe)", re.I)

def mean(x): return sum(x)/len(x) if x else float("nan")

res = {}
for name, d in RUNS.items():
    st = json.loads((d / "results" / "state.json").read_text())
    rows = json.loads((d / "results" / "all_rows.json").read_text())
    fid = defaultdict(list); text = defaultdict(list); words = defaultdict(list); scene = defaultdict(list)
    per = {}
    for r in rows:
        if r["condition"] == "origin":
            fid[("origin", 0)].append(r["visual_fidelity"]); continue
        k = (r["condition"], r["level"])
        text[k].append(r["text_coverage_mean"]); words[k].append(r["words"])
        if r["visual_fidelity"] is not None:
            fid[k].append(r["visual_fidelity"]); scene[k].append(r["scene_intact"])
            per[(r["concept"], r["seed"], r["condition"], r["level"])] = r["visual_fidelity"]
    paired = {}
    for c in ["ask_above", "ask_source"]:
        for lv in [3, 5, 8]:
            w = t = l = 0
            for (cc, s, cond, lev), v in per.items():
                if cond != c or lev != lv: continue
                p = per.get((cc, s, "plain", lv))
                if p is None: continue
                w += v > p + 1e-9; l += v < p - 1e-9; t += abs(v - p) <= 1e-9
            paired[f"{c}_L{lv}"] = [w, t, l]
    # source vs above at L8
    w = t = l = 0
    for (cc, s, cond, lev), v in per.items():
        if cond == "ask_source" and lev == 8:
            p = per[(cc, s, "ask_above", 8)]
            w += v > p + 1e-9; l += v < p - 1e-9; t += abs(v - p) <= 1e-9
    paired["source_vs_above_L8"] = [w, t, l]
    # questions/answers
    qa = defaultdict(lambda: {"n": 0, "dontknow": 0, "q_words": [], "a_words": []})
    for key, ch in st["chains"].items():
        for lv in ch["levels"]:
            if lv.get("question"):
                b = qa[ch["condition"]]; b["n"] += 1
                b["q_words"].append(len(re.findall(r"\w+", lv["question"])))
                b["a_words"].append(len(re.findall(r"\w+", lv["answer"] or "")))
                if DONT_KNOW.search(lv["answer"] or ""): b["dontknow"] += 1
    qa_sum = {c: {"answers": b["n"], "answers_with_dont_know_phrase": b["dontknow"],
                  "q_words_mean": round(mean(b["q_words"]), 1), "a_words_mean": round(mean(b["a_words"]), 1)} for c, b in qa.items()}
    ceo_words = [v["words"] for v in st["ceo"].values()]
    # per-concept L8
    pc = defaultdict(list)
    for (cc, s, cond, lev), v in per.items():
        if lev == 8: pc[(cc, cond)].append(v)
    res[name] = {
        "fidelity": {f"{c}_L{lv}": round(mean(fid[(c, lv)]), 4) for c in CONDS for lv in LEVELS},
        "n": {f"{c}_L{lv}": len(fid[(c, lv)]) for c in CONDS for lv in LEVELS},
        "origin_fidelity": round(mean(fid[("origin", 0)]), 4),
        "scene_intact": {f"{c}_L{lv}": round(mean(scene[(c, lv)]), 4) for c in CONDS for lv in LEVELS},
        "text_coverage": {f"{c}_L{lv}": round(mean(text[(c, lv)]), 4) for c in CONDS for lv in range(1, 9)},
        "words": {f"{c}_L{lv}": round(mean(words[(c, lv)]), 1) for c in CONDS for lv in range(1, 9)},
        "paired_vs_plain_win_tie_loss": paired,
        "qa": qa_sum,
        "ceo_words_mean": round(mean(ceo_words), 1),
        "L8_per_concept": {f"{cc}_{cond}": round(mean(v), 4) for (cc, cond), v in sorted(pc.items())},
        "l8_full_score_count": {c: sum(1 for (cc, s, cond, lev), v in per.items() if cond == c and lev == 8 and v >= 0.999) for c in CONDS},
        "draw_errors": sum(1 for d in st["drawings"].values() if d.get("error")),
    }
(OUT / "comparison.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
for name in res:
    print("==", name)
    for c in CONDS:
        print(f"  {c:11s}", " ".join(f"L{lv}={res[name]['fidelity'][f'{c}_L{lv}']*100:5.1f}%" for lv in LEVELS),
              " text L8", f"{res[name]['text_coverage'][f'{c}_L8']*100:.1f}%", " words L8", res[name]["words"][f"{c}_L8"])
    print("  origin", res[name]["origin_fidelity"], "ceo words", res[name]["ceo_words_mean"], "draw errors", res[name]["draw_errors"])
    print("  paired", res[name]["paired_vs_plain_win_tie_loss"])
    print("  qa", res[name]["qa"])
    print("  L8 full score", res[name]["l8_full_score_count"])
    print("  L8 per concept", res[name]["L8_per_concept"])
