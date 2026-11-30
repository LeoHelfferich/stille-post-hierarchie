#!/usr/bin/env python3
"""Run 2 of Stille Post: word limits, role priorities, ask-source. Local only."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import threading
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from config import (  # noqa: E402
    ARTIST_MODEL,
    ARTIST_TEMPERATURE,
    CHAIN_MODEL,
    CHAIN_TEMPERATURE,
    CONCEPTS,
    CONDITIONS,
    COST_CAP_USD,
    DEPTHS,
    JUDGE_MODEL,
    JUDGE_TEMPERATURE,
    ROLES,
    SEEDS,
    SVG_SIZE,
    WORD_LIMIT,
    WORD_LIMIT_CEO,
    REASONING_EFFORT,
)
from xai_client import CostCapExceeded, XAIClient  # noqa: E402
from agy_client import RouterClient  # noqa: E402
from prompts import (  # noqa: E402
    answer_question_prompt,
    artist_prompt,
    artist_repair_prompt,
    ask_question_prompt,
    ceo_briefing_prompt,
    judge_prompt,
    pass_after_answer_prompt,
    pass_briefing_prompt,
    shorten_prompt,
)
from util import (  # noqa: E402
    char_ngram_cosine,
    extract_svg,
    mean,
    median,
    render_svg_to_png,
    stdev,
    text_item_coverage,
    word_count,
)

RESULTS = ROOT / "results"
RENDER = ROOT / "render"
LOGS = ROOT / "logs"
STATE_PATH = RESULTS / "state.json"
STATE_LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"ceo": {}, "chains": {}, "drawings": {}, "judgements": {}, "cost_usd": 0.0}


def save_state(state: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2)
    with STATE_LOCK:
        tmp = STATE_PATH.with_suffix(".json.tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(STATE_PATH)


def concept_by_id(cid: str) -> dict:
    for c in CONCEPTS:
        if c["id"] == cid:
            return c
    raise KeyError(cid)


def item_ids(concept: dict) -> list[str]:
    return [it["id"] for it in concept["items"]]


def brief_record(text: str, concept: dict, ceo_text: str | None) -> dict:
    cov = text_item_coverage(text, item_ids(concept))
    return {
        "text": text,
        "text_coverage": cov,
        "text_coverage_mean": mean(list(cov.values())),
        "sim_to_concept": round(char_ngram_cosine(text, concept["concept"]), 4),
        "sim_to_ceo": round(char_ngram_cosine(text, ceo_text), 4) if ceo_text else 1.0,
        "chars": len(text),
        "words": word_count(text),
    }


def enforce_limit(client: XAIClient, text: str, limit: int, seed: int, purpose: str) -> str:
    if word_count(text) <= limit + 5:
        return text
    res = client.chat(
        model=CHAIN_MODEL,
        messages=shorten_prompt(text, limit),
        temperature=0.2,
        max_tokens=220,
        seed=seed,
        purpose=purpose,
    )
    short = res["text"]
    return short if short.strip() else text


def run_ceo(client: XAIClient, state: dict, concept: dict, seed: int) -> str:
    key = f"{concept['id']}|{seed}"
    if key in state["ceo"]:
        return state["ceo"][key]["text"]
    result = client.chat(
        model=CHAIN_MODEL,
        messages=ceo_briefing_prompt(concept["concept"], ROLES[1]["title"], WORD_LIMIT_CEO),
        temperature=CHAIN_TEMPERATURE,
        max_tokens=300,
        seed=seed,
        purpose=f"ceo:{key}",
    )
    text = enforce_limit(client, result["text"], WORD_LIMIT_CEO, seed + 17, f"ceo-short:{key}")
    rec = brief_record(text, concept, None)
    rec["sim_to_ceo"] = 1.0
    rec["model"] = result["model"]
    rec["cost"] = result["cost"]
    rec["at"] = now_iso()
    state["ceo"][key] = rec
    state["cost_usd"] = float(state.get("cost_usd") or 0)
    save_state(state)
    return rec["text"]


def lower_title(level_idx: int) -> str:
    if level_idx + 1 < len(ROLES):
        return ROLES[level_idx + 1]["title"]
    return "die Person, die die Illustration umsetzt"


def run_chain(
    client: XAIClient,
    state: dict,
    concept: dict,
    seed: int,
    condition: str,
    ceo_text: str,
) -> list[dict]:
    key = f"{concept['id']}|{seed}|{condition}"
    if key in state["chains"] and len(state["chains"][key].get("levels") or []) == len(ROLES):
        return state["chains"][key]["levels"]

    levels: list[dict] = []
    if key in state["chains"] and state["chains"][key].get("levels"):
        levels = state["chains"][key]["levels"]

    if not levels:
        rec = brief_record(ceo_text, concept, ceo_text)
        rec.update(
            {
                "role": ROLES[0]["title"],
                "role_id": ROLES[0]["id"],
                "level": 1,
                "question": None,
                "answer": None,
                "asked_whom": None,
            }
        )
        levels.append(rec)

    for idx in range(len(levels), len(ROLES)):
        role = ROLES[idx]
        upper = ROLES[idx - 1]
        incoming = levels[idx - 1]["text"]
        question = None
        answer = None
        asked_whom = None

        if condition in ("ask_above", "ask_source"):
            if condition == "ask_source":
                target = ROLES[0]
                target_kind = "source"
                answer_briefing = ceo_text
                answer_concept = concept["concept"]
            else:
                target = upper
                target_kind = "above"
                answer_briefing = incoming
                answer_concept = concept["concept"] if idx == 1 else None

            asked_whom = target["title"]
            qres = client.chat(
                model=CHAIN_MODEL,
                messages=ask_question_prompt(
                    role_title=role["title"],
                    role_lens=role["lens"],
                    priority=role["priority"],
                    briefing=incoming,
                    target_title=target["title"],
                    target_kind=target_kind,
                ),
                temperature=CHAIN_TEMPERATURE,
                max_tokens=180,
                seed=seed * 100 + idx,
                purpose=f"ask:{key}|L{idx+1}",
            )
            question = qres["text"]
            ares = client.chat(
                model=CHAIN_MODEL,
                messages=answer_question_prompt(
                    role_title=target["title"],
                    my_briefing=answer_briefing,
                    question=question,
                    asker_title=role["title"],
                    original_concept=answer_concept,
                ),
                temperature=CHAIN_TEMPERATURE,
                max_tokens=220,
                seed=seed * 100 + idx + 50,
                purpose=f"answer:{key}|L{idx+1}",
            )
            answer = ares["text"]
            messages = pass_after_answer_prompt(
                role_title=role["title"],
                role_lens=role["lens"],
                priority=role["priority"],
                lower_title=lower_title(idx),
                briefing=incoming,
                question=question,
                answer=answer,
                answer_from=target["title"],
                word_limit=WORD_LIMIT,
            )
        else:
            messages = pass_briefing_prompt(
                role_title=role["title"],
                role_lens=role["lens"],
                priority=role["priority"],
                upper_title=upper["title"],
                lower_title=lower_title(idx),
                briefing=incoming,
                word_limit=WORD_LIMIT,
            )

        res = client.chat(
            model=CHAIN_MODEL,
            messages=messages,
            temperature=CHAIN_TEMPERATURE,
            max_tokens=220,
            seed=seed * 100 + idx + 7,
            purpose=f"brief:{key}|L{idx+1}",
        )
        text = enforce_limit(
            client, res["text"], WORD_LIMIT, seed * 100 + idx + 91, f"short:{key}|L{idx+1}"
        )
        rec = brief_record(text, concept, ceo_text)
        rec.update(
            {
                "role": role["title"],
                "role_id": role["id"],
                "level": idx + 1,
                "question": question,
                "answer": answer,
                "asked_whom": asked_whom,
                "cost": res["cost"],
                "at": now_iso(),
            }
        )
        levels.append(rec)
        state["chains"][key] = {
            "concept": concept["id"],
            "seed": seed,
            "condition": condition,
            "levels": levels,
            "updated": now_iso(),
        }
        save_state(state)
        print(
            f"  chain {key} L{idx+1} {role['title']}: "
            f"words={rec['words']} cov={rec['text_coverage_mean']:.2f}",
            flush=True,
        )
    return levels


def drawing_key(concept_id: str, seed: int, condition: str, level: int) -> str:
    return f"{concept_id}|{seed}|{condition}|L{level}"


def draw_one(
    client: XAIClient,
    concept: dict,
    seed: int,
    condition: str,
    level: int,
    briefing: str,
) -> dict:
    key = drawing_key(concept["id"], seed, condition, level)
    out_dir = RENDER / concept["id"] / condition / f"seed{seed}"
    svg_path = out_dir / f"level{level:02d}.svg"
    png_path = out_dir / f"level{level:02d}.png"

    error = None
    res: dict = {"cost": 0.0, "text": ""}
    svg = ""
    try:
        res = client.chat(
            model=ARTIST_MODEL,
            messages=artist_prompt(briefing),
            temperature=ARTIST_TEMPERATURE,
            max_tokens=4096,
            seed=seed * 1000 + level,
            purpose=f"svg:{key}",
        )
        svg = extract_svg(res["text"])
        try:
            render_svg_to_png(svg, png_path, SVG_SIZE)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
            repair = client.chat(
                model=ARTIST_MODEL,
                messages=artist_repair_prompt(briefing, svg, error),
                temperature=0.0,
                max_tokens=4096,
                seed=seed * 1000 + level + 77,
                purpose=f"svg-repair:{key}",
            )
            svg = extract_svg(repair["text"])
            try:
                render_svg_to_png(svg, png_path, SVG_SIZE)
                error = None
            except Exception as exc2:  # noqa: BLE001
                error = f"{type(exc2).__name__}: {exc2}"
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"

    if error is None and svg:
        svg_path.write_text(svg, encoding="utf-8")

    return {
        "key": key,
        "concept": concept["id"],
        "seed": seed,
        "condition": condition,
        "level": level,
        "svg": str(svg_path) if error is None else None,
        "png": str(png_path) if error is None else None,
        "error": error,
        "cost": res.get("cost") or 0.0,
        "at": now_iso(),
    }


def parse_judge(text: str, ids: list[str]) -> dict:
    blob = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start, end = blob.find("{"), blob.rfind("}")
    if start != -1 and end != -1:
        blob = blob[start : end + 1]
    scores = {i: 0.0 for i in ids}
    scene = 0.0
    comment = ""
    try:
        data = json.loads(blob)
        raw_scores = data.get("scores") or {}
        for i in ids:
            if i in raw_scores:
                try:
                    val = float(raw_scores[i])
                    scores[i] = 0.0 if val < 0.25 else (0.5 if val < 0.75 else 1.0)
                except (TypeError, ValueError):
                    pass
        try:
            scene = max(0.0, min(1.0, float(data.get("scene_intact") or 0)))
        except (TypeError, ValueError):
            scene = 0.0
        comment = str(data.get("comment") or "")
    except json.JSONDecodeError:
        comment = f"unparseable judge output: {text[:200]}"
    return {
        "scores": scores,
        "fidelity": mean([scores[i] for i in ids]),
        "scene_intact": scene,
        "comment": comment,
    }


def judge_one(client: XAIClient, concept: dict, png_path: str, key: str) -> dict:
    import base64

    raw = Path(png_path).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": judge_prompt(concept["items"])},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ],
        }
    ]
    res = client.chat(
        model=JUDGE_MODEL,
        messages=messages,
        temperature=JUDGE_TEMPERATURE,
        max_tokens=400,
        seed=1,
        purpose=f"judge:{key}",
    )
    parsed = parse_judge(res["text"], item_ids(concept))
    parsed.update({"key": key, "raw": res["text"], "cost": res["cost"], "at": now_iso(), "png": png_path})
    return parsed


def export_tables(state: dict) -> None:
    rows = []
    for chain in state["chains"].values():
        concept = concept_by_id(chain["concept"])
        ids = item_ids(concept)
        for lvl in chain["levels"]:
            level = lvl["level"]
            dkey = drawing_key(chain["concept"], chain["seed"], chain["condition"], level)
            draw = state["drawings"].get(dkey, {})
            judge = state["judgements"].get(dkey, {})
            scores = judge.get("scores") or {}
            row = {
                "concept": chain["concept"],
                "seed": chain["seed"],
                "condition": chain["condition"],
                "level": level,
                "role": lvl.get("role"),
                "words": lvl.get("words"),
                "text_coverage_mean": round(lvl.get("text_coverage_mean") or 0, 4),
                "sim_to_concept": lvl.get("sim_to_concept"),
                "sim_to_ceo": lvl.get("sim_to_ceo"),
                "visual_fidelity": judge.get("fidelity"),
                "scene_intact": judge.get("scene_intact"),
                "judge_comment": judge.get("comment"),
                "png": draw.get("png"),
                "svg_error": draw.get("error"),
                "asked_whom": lvl.get("asked_whom"),
            }
            for i in ids:
                row[f"text_{i}"] = (lvl.get("text_coverage") or {}).get(i)
                row[f"vis_{i}"] = scores.get(i)
            rows.append(row)

    for key, draw in state["drawings"].items():
        if draw.get("condition") != "origin":
            continue
        concept = concept_by_id(draw["concept"])
        judge = state["judgements"].get(key, {})
        scores = judge.get("scores") or {}
        row = {
            "concept": draw["concept"],
            "seed": draw["seed"],
            "condition": "origin",
            "level": 0,
            "role": "Originalkonzept",
            "words": word_count(concept["concept"]),
            "text_coverage_mean": 1.0,
            "sim_to_concept": 1.0,
            "sim_to_ceo": None,
            "visual_fidelity": judge.get("fidelity"),
            "scene_intact": judge.get("scene_intact"),
            "judge_comment": judge.get("comment"),
            "png": draw.get("png"),
            "svg_error": draw.get("error"),
            "asked_whom": None,
        }
        for i in item_ids(concept):
            row[f"text_{i}"] = 1.0
            row[f"vis_{i}"] = scores.get(i)
        rows.append(row)

    rows.sort(key=lambda r: (r["concept"], r["condition"], r["seed"], r["level"]))
    (RESULTS / "all_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    cols: list[str] = []
    seen = set()
    for r in rows:
        for k in r:
            if k not in seen:
                seen.add(k)
                cols.append(k)
    with (RESULTS / "all_rows.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    def _agg(vals: list[float]) -> dict:
        return {
            "n": len(vals),
            "mean": round(mean(vals), 4),
            "sd": round(stdev(vals), 4),
            "median": round(median(vals), 4),
            "min": round(min(vals), 4) if vals else None,
            "max": round(max(vals), 4) if vals else None,
        }

    headline = []
    buckets: dict[tuple, dict[str, list[float]]] = defaultdict(lambda: {"vis": [], "scene": [], "text": [], "words": []})
    for r in rows:
        if r["condition"] == "origin":
            continue
        k = (r["condition"], r["level"])
        if r["visual_fidelity"] is not None:
            buckets[k]["vis"].append(float(r["visual_fidelity"]))
        if r["scene_intact"] is not None:
            buckets[k]["scene"].append(float(r["scene_intact"]))
        if r["text_coverage_mean"] is not None:
            buckets[k]["text"].append(float(r["text_coverage_mean"]))
        if r.get("words") is not None:
            buckets[k]["words"].append(float(r["words"]))
    for (cond, level), b in sorted(buckets.items()):
        headline.append(
            {
                "condition": cond,
                "level": level,
                "visual_fidelity": _agg(b["vis"]),
                "scene_intact": _agg(b["scene"]),
                "text_coverage": _agg(b["text"]),
                "words": _agg(b["words"]),
            }
        )
    (RESULTS / "headline.json").write_text(json.dumps(headline, ensure_ascii=False, indent=2), encoding="utf-8")

    per_concept = []
    cb: dict[tuple, dict[str, list[float]]] = defaultdict(lambda: {"vis": [], "scene": [], "text": []})
    for r in rows:
        if r["visual_fidelity"] is None:
            continue
        k = (r["concept"], r["condition"], r["level"])
        cb[k]["vis"].append(float(r["visual_fidelity"]))
        if r["scene_intact"] is not None:
            cb[k]["scene"].append(float(r["scene_intact"]))
        if r["text_coverage_mean"] is not None:
            cb[k]["text"].append(float(r["text_coverage_mean"]))
    for (cid, cond, level), b in sorted(cb.items()):
        per_concept.append(
            {
                "concept": cid,
                "condition": cond,
                "level": level,
                "visual_fidelity": _agg(b["vis"]),
                "scene_intact": _agg(b["scene"]),
                "text_coverage": _agg(b["text"]),
            }
        )
    (RESULTS / "summary.json").write_text(json.dumps(per_concept, ensure_ascii=False, indent=2), encoding="utf-8")

    # flat csv for the headline depths
    with (RESULTS / "headline_flat.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "condition",
                "level",
                "n",
                "vis_mean",
                "vis_sd",
                "vis_median",
                "vis_min",
                "vis_max",
                "scene_mean",
                "scene_sd",
                "text_mean",
                "text_sd",
                "words_mean",
            ]
        )
        for h in headline:
            vf, sc, tc, wd = h["visual_fidelity"], h["scene_intact"], h["text_coverage"], h["words"]
            w.writerow(
                [
                    h["condition"],
                    h["level"],
                    vf["n"],
                    vf["mean"],
                    vf["sd"],
                    vf["median"],
                    vf["min"],
                    vf["max"],
                    sc["mean"],
                    sc["sd"],
                    tc["mean"],
                    tc["sd"],
                    wd["mean"],
                ]
            )


def _png_ok(rec: dict | None) -> bool:
    return bool(rec and rec.get("png") and Path(rec["png"]).exists())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-draw", action="store_true")
    parser.add_argument("--skip-judge", action="store_true")
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--agy-parallel", type=int, default=6)
    parser.add_argument("--only-levels", type=str, default="",
                        help="Comma-separated briefing levels to draw, e.g. 0,1,3,5,8. Empty = all.")
    args = parser.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    RENDER.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    state = load_state()
    already = float(state.get("cost_usd") or 0.0)
    client = RouterClient(cost_cap_usd=max(0.05, COST_CAP_USD - already), log_path=str(LOGS / "api.jsonl"), reasoning_effort=REASONING_EFFORT, agy_log_path=str(LOGS / "agy.jsonl"), max_agy_parallel=args.agy_parallel)

    print(
        f"start {now_iso()}  prior_cost=${already:.4f}  remaining_cap=${client.cost_cap_usd:.4f}",
        flush=True,
    )

    try:
        for concept in CONCEPTS:
            for seed in SEEDS:
                text = run_ceo(client, state, concept, seed)
                rec = state["ceo"][f"{concept['id']}|{seed}"]
                print(
                    f"CEO {concept['id']} seed{seed}: {rec['words']}w cov={rec['text_coverage_mean']:.2f}",
                    flush=True,
                )

        # Independent chains in parallel
        chain_jobs = []
        for concept in CONCEPTS:
            for seed in SEEDS:
                ceo_text = state["ceo"][f"{concept['id']}|{seed}"]["text"]
                for cond in CONDITIONS:
                    key = f"{concept['id']}|{seed}|{cond['id']}"
                    if key in state["chains"] and len(state["chains"][key].get("levels") or []) == len(ROLES):
                        continue
                    chain_jobs.append((concept, seed, cond["id"], ceo_text))
        print(f"chains to run: {len(chain_jobs)}", flush=True)

        def _chain_job(item):
            concept, seed, cond, ceo_text = item
            print(f"CHAIN {concept['id']} seed{seed} {cond}", flush=True)
            return run_chain(client, state, concept, seed, cond, ceo_text)

        with ThreadPoolExecutor(max_workers=max(1, args.max_workers)) as pool:
            futs = [pool.submit(_chain_job, job) for job in chain_jobs]
            for fut in as_completed(futs):
                fut.result()

        if not args.skip_draw:
            jobs = []
            # origin once per concept/seed
            for concept in CONCEPTS:
                for seed in SEEDS:
                    jobs.append(("origin", concept, seed, "origin", 0, concept["concept"]))
            # L1 once per concept/seed (shared CEO briefing) drawn under condition 'plain', then copied
            for concept in CONCEPTS:
                for seed in SEEDS:
                    ceo_text = state["ceo"][f"{concept['id']}|{seed}"]["text"]
                    jobs.append(("l1", concept, seed, "plain", 1, ceo_text))
            # L2-L8 per condition
            for concept in CONCEPTS:
                for seed in SEEDS:
                    for cond in CONDITIONS:
                        key = f"{concept['id']}|{seed}|{cond['id']}"
                        for lvl in state["chains"][key]["levels"]:
                            if lvl["level"] == 1:
                                continue
                            jobs.append(("chain", concept, seed, cond["id"], lvl["level"], lvl["text"]))

            pending = []
            for kind, concept, seed, cond, level, briefing in jobs:
                if kind == "origin":
                    key = f"{concept['id']}|{seed}|origin|L0"
                else:
                    key = drawing_key(concept["id"], seed, cond, level)
                if _png_ok(state["drawings"].get(key)):
                    continue
                pending.append((kind, concept, seed, cond, level, briefing, key))

            if args.only_levels.strip():
                allowed = {int(x) for x in args.only_levels.split(",") if x.strip() != ""}
                jobs = [j for j in jobs if j[4] in allowed]
                pending = [j for j in pending if j[4] in allowed]
                print(f"restricted to levels {sorted(allowed)}", flush=True)
            print(f"drawings to make: {len(pending)} / {len(jobs)}", flush=True)

            def _draw_job(item):
                kind, concept, seed, cond, level, briefing, key = item
                rec = draw_one(client, concept, seed, cond, level, briefing)
                rec["key"] = key
                return key, rec, kind

            with ThreadPoolExecutor(max_workers=max(1, args.max_workers)) as pool:
                futs = [pool.submit(_draw_job, item) for item in pending]
                for fut in as_completed(futs):
                    key, rec, kind = fut.result()
                    state["drawings"][key] = rec
                    # Reuse L1 drawing across conditions
                    if kind == "l1" and rec.get("png"):
                        for cond in CONDITIONS:
                            ckey = drawing_key(concept_by_id(rec["concept"])["id"], rec["seed"], cond["id"], 1)
                            if ckey == key:
                                continue
                            copy = dict(rec)
                            copy["key"] = ckey
                            copy["condition"] = cond["id"]
                            copy["shared_from"] = key
                            state["drawings"][ckey] = copy
                    state["cost_usd"] = already + client.cost_usd
                    save_state(state)
                    status = "ok" if rec.get("png") else f"FAIL {rec.get('error')}"
                    print(f"  draw {key}: {status}", flush=True)

            # Ensure L1 copies exist even if they were drawn in a previous run
            for concept in CONCEPTS:
                for seed in SEEDS:
                    src = state["drawings"].get(drawing_key(concept["id"], seed, "plain", 1))
                    if not _png_ok(src):
                        continue
                    for cond in CONDITIONS:
                        ckey = drawing_key(concept["id"], seed, cond["id"], 1)
                        if not _png_ok(state["drawings"].get(ckey)):
                            copy = dict(src)
                            copy["key"] = ckey
                            copy["condition"] = cond["id"]
                            copy["shared_from"] = src["key"]
                            state["drawings"][ckey] = copy
            save_state(state)

        if not args.skip_judge:
            # Deduplicate judgements by png path so shared L1 is judged once
            by_png: dict[str, list[str]] = defaultdict(list)
            for key, draw in state["drawings"].items():
                if _png_ok(draw):
                    by_png[str(Path(draw["png"]).resolve())].append(key)

            judge_jobs = []
            seen_png = set()
            for key, draw in state["drawings"].items():
                if not _png_ok(draw):
                    continue
                png = str(Path(draw["png"]).resolve())
                if png in seen_png:
                    continue
                if any(k in state["judgements"] and state["judgements"][k].get("scores") for k in by_png[png]):
                    continue
                seen_png.add(png)
                judge_jobs.append((key, concept_by_id(draw["concept"]), draw["png"], by_png[png]))

            print(f"judgements to make: {len(judge_jobs)}", flush=True)

            def _judge_job(item):
                key, concept, png, keys = item
                rec = judge_one(client, concept, png, key)
                return keys, rec

            with ThreadPoolExecutor(max_workers=max(1, args.max_workers)) as pool:
                futs = [pool.submit(_judge_job, item) for item in judge_jobs]
                for fut in as_completed(futs):
                    keys, rec = fut.result()
                    for k in keys:
                        copied = dict(rec)
                        copied["key"] = k
                        state["judgements"][k] = copied
                    state["cost_usd"] = already + client.cost_usd
                    save_state(state)
                    print(
                        f"  judge {keys[0]}: fid={rec.get('fidelity')} intact={rec.get('scene_intact')} {rec.get('comment')}",
                        flush=True,
                    )

    except CostCapExceeded as exc:
        print(f"STOPPED: {exc}", flush=True)

    session_cost = client.cost_usd
    total_cost = already + session_cost
    state["cost_usd"] = total_cost
    state["cost_report"] = {
        "prior_usd": already,
        "session_usd": session_cost,
        "total_usd": total_cost,
        "session_calls": client.calls,
        "session_prompt_tokens": client.prompt_tokens,
        "session_completion_tokens": client.completion_tokens,
        "at": now_iso(),
        "chain_model": CHAIN_MODEL,
        "artist_model": ARTIST_MODEL,
        "judge_model": JUDGE_MODEL,
        "provider": "agy (chain/artist) + xai (judge)",
        "agy_calls": client.agy_calls, "agy_failures": client.agy_failures, "agy_input_tokens": client.agy_input_tokens, "agy_output_tokens": client.agy_output_tokens, "agy_thinking_tokens": client.agy_thinking_tokens, "agy_seconds": round(client.agy_seconds, 1),
        "reasoning_effort": REASONING_EFFORT,
        "session_reasoning_tokens": client.reasoning_tokens,
    }
    save_state(state)
    export_tables(state)
    (RESULTS / "cost.json").write_text(
        json.dumps(state["cost_report"], ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"done {now_iso()} session=${session_cost:.4f} total=${total_cost:.4f} calls={client.calls}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise
