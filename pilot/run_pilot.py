#!/usr/bin/env python3
"""Run the Stille-Post hierarchy telephone-game pilot. Local only."""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # result files store paths relative to this folder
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
)
from openrouter_client import CostCapExceeded, OpenRouterClient  # noqa: E402
from prompts import (  # noqa: E402
    answer_question_prompt,
    artist_prompt,
    artist_repair_prompt,
    ask_question_prompt,
    ceo_briefing_prompt,
    judge_prompt,
    pass_after_answer_prompt,
    pass_briefing_prompt,
)
from util import (  # noqa: E402
    char_ngram_cosine,
    extract_svg,
    mean,
    render_svg_to_png,
    text_item_coverage,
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
    }


def run_ceo(client: OpenRouterClient, state: dict, concept: dict, seed: int) -> str:
    key = f"{concept['id']}|{seed}"
    if key in state["ceo"]:
        return state["ceo"][key]["text"]
    messages = ceo_briefing_prompt(concept["concept"], ROLES[1]["title"])
    result = client.chat(
        model=CHAIN_MODEL,
        messages=messages,
        temperature=CHAIN_TEMPERATURE,
        max_tokens=500,
        seed=seed,
        purpose=f"ceo:{key}",
    )
    rec = brief_record(result["text"], concept, None)
    rec["sim_to_ceo"] = 1.0
    rec["model"] = result["model"]
    rec["cost"] = result["cost"]
    rec["at"] = now_iso()
    state["ceo"][key] = rec
    state["cost_usd"] = client.cost_usd
    save_state(state)
    return rec["text"]


def lower_title(level_idx: int) -> str:
    if level_idx + 1 < len(ROLES):
        return ROLES[level_idx + 1]["title"]
    return "die Person, die die Illustration umsetzt"


def run_chain(
    client: OpenRouterClient,
    state: dict,
    concept: dict,
    seed: int,
    condition: str,
    ceo_text: str,
) -> list[dict]:
    key = f"{concept['id']}|{seed}|{condition}"
    if key in state["chains"] and len(state["chains"][key]["levels"]) == len(ROLES):
        return state["chains"][key]["levels"]

    levels: list[dict] = []
    if key in state["chains"] and state["chains"][key].get("levels"):
        levels = state["chains"][key]["levels"]

    # Level 1 (index 0) is always the CEO briefing, shared across conditions.
    if not levels:
        rec = brief_record(ceo_text, concept, ceo_text)
        rec["role"] = ROLES[0]["title"]
        rec["role_id"] = ROLES[0]["id"]
        rec["level"] = 1
        rec["question"] = None
        rec["answer"] = None
        levels.append(rec)

    for idx in range(len(levels), len(ROLES)):
        role = ROLES[idx]
        upper = ROLES[idx - 1]
        incoming = levels[idx - 1]["text"]
        question = None
        answer = None
        if condition == "askback":
            qres = client.chat(
                model=CHAIN_MODEL,
                messages=ask_question_prompt(
                    role_title=role["title"],
                    role_lens=role["lens"],
                    upper_title=upper["title"],
                    lower_title=lower_title(idx),
                    briefing=incoming,
                ),
                temperature=CHAIN_TEMPERATURE,
                max_tokens=200,
                seed=seed * 100 + idx,
                purpose=f"ask:{key}|L{idx+1}",
            )
            question = qres["text"]
            ares = client.chat(
                model=CHAIN_MODEL,
                messages=answer_question_prompt(
                    role_title=upper["title"],
                    my_briefing=incoming,
                    question=question,
                    lower_title=role["title"],
                    original_concept=concept["concept"] if idx == 1 else None,
                ),
                temperature=CHAIN_TEMPERATURE,
                max_tokens=300,
                seed=seed * 100 + idx + 50,
                purpose=f"answer:{key}|L{idx+1}",
            )
            answer = ares["text"]
            messages = pass_after_answer_prompt(
                role_title=role["title"],
                role_lens=role["lens"],
                upper_title=upper["title"],
                lower_title=lower_title(idx),
                briefing=incoming,
                question=question,
                answer=answer,
            )
        else:
            messages = pass_briefing_prompt(
                role_title=role["title"],
                role_lens=role["lens"],
                upper_title=upper["title"],
                lower_title=lower_title(idx),
                briefing=incoming,
            )
        res = client.chat(
            model=CHAIN_MODEL,
            messages=messages,
            temperature=CHAIN_TEMPERATURE,
            max_tokens=500,
            seed=seed * 100 + idx + 7,
            purpose=f"brief:{key}|L{idx+1}",
        )
        rec = brief_record(res["text"], concept, ceo_text)
        rec.update(
            {
                "role": role["title"],
                "role_id": role["id"],
                "level": idx + 1,
                "question": question,
                "answer": answer,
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
        state["cost_usd"] = client.cost_usd
        save_state(state)
        print(
            f"  chain {key} L{idx+1} {role['title']}: "
            f"coverage={rec['text_coverage_mean']:.2f} sim={rec['sim_to_concept']:.2f}",
            flush=True,
        )

    return levels


def drawing_key(concept_id: str, seed: int, condition: str, level: int) -> str:
    return f"{concept_id}|{seed}|{condition}|L{level}"


def draw_one(
    client: OpenRouterClient,
    concept: dict,
    seed: int,
    condition: str,
    level: int,
    briefing: str,
    existing: dict | None,
) -> dict:
    key = drawing_key(concept["id"], seed, condition, level)
    if existing and existing.get("png") and Path(existing["png"]).exists():
        return existing

    out_dir = RENDER / concept["id"] / condition / f"seed{seed}"
    svg_path = out_dir / f"level{level:02d}.svg"
    png_path = out_dir / f"level{level:02d}.png"

    error = None
    res = {"cost": 0.0, "text": ""}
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
                temperature=0.2,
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
        svg = ""

    if error is None:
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
        "cost": res["cost"],
        "at": now_iso(),
    }


def draw_direct_concept(client: OpenRouterClient, state: dict, concept: dict, seed: int) -> dict:
    """Ceiling: artist draws the original concept with no telephone chain."""
    key = f"{concept['id']}|{seed}|origin|L0"
    if key in state["drawings"] and state["drawings"][key].get("png") and Path(state["drawings"][key]["png"]).exists():
        return state["drawings"][key]
    rec = draw_one(client, concept, seed, "origin", 0, concept["concept"], state["drawings"].get(key))
    rec["key"] = key
    state["drawings"][key] = rec
    state["cost_usd"] = client.cost_usd
    save_state(state)
    return rec


def judge_one(client: OpenRouterClient, concept: dict, png_path: str, key: str, existing: dict | None) -> dict:
    if existing and existing.get("scores"):
        return existing
    import base64

    raw = Path(png_path).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    prompt = judge_prompt(concept["items"])
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ],
        }
    ]
    res = client.chat(
        model=JUDGE_MODEL,
        messages=messages,
        temperature=JUDGE_TEMPERATURE,
        max_tokens=500,
        seed=1,
        purpose=f"judge:{key}",
    )
    parsed = parse_judge(res["text"], item_ids(concept))
    parsed.update({"key": key, "raw": res["text"], "cost": res["cost"], "at": now_iso(), "png": png_path})
    return parsed


def parse_judge(text: str, ids: list[str]) -> dict:
    blob = text.strip()
    blob = re_json(blob)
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
            scene = float(data.get("scene_intact") or 0)
            scene = max(0.0, min(1.0, scene))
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


def re_json(text: str) -> str:
    text = text.strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        return text[start : end + 1]
    return text


def export_tables(state: dict) -> None:
    rows = []
    for key, chain in state["chains"].items():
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
                "text_coverage_mean": round(lvl.get("text_coverage_mean") or 0, 4),
                "sim_to_concept": lvl.get("sim_to_concept"),
                "sim_to_ceo": lvl.get("sim_to_ceo"),
                "visual_fidelity": judge.get("fidelity"),
                "scene_intact": judge.get("scene_intact"),
                "judge_comment": judge.get("comment"),
                "png": draw.get("png"),
                "svg_error": draw.get("error"),
                "briefing_chars": lvl.get("chars"),
                "had_askback": bool(lvl.get("question")),
            }
            for i in ids:
                row[f"text_{i}"] = (lvl.get("text_coverage") or {}).get(i)
                row[f"vis_{i}"] = scores.get(i)
            rows.append(row)

    # origin drawings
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
            "text_coverage_mean": 1.0,
            "sim_to_concept": 1.0,
            "sim_to_ceo": None,
            "visual_fidelity": judge.get("fidelity"),
            "scene_intact": judge.get("scene_intact"),
            "judge_comment": judge.get("comment"),
            "png": draw.get("png"),
            "svg_error": draw.get("error"),
            "briefing_chars": len(concept["concept"]),
            "had_askback": False,
        }
        for i in item_ids(concept):
            row[f"text_{i}"] = 1.0
            row[f"vis_{i}"] = scores.get(i)
        rows.append(row)

    rows.sort(key=lambda r: (r["concept"], r["condition"], r["seed"], r["level"]))
    (RESULTS / "all_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    # CSV with a stable union of columns
    cols: list[str] = []
    seen = set()
    for r in rows:
        for k in r:
            if k not in seen:
                seen.add(k)
                cols.append(k)
    import csv

    with (RESULTS / "all_rows.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    # Summary: mean visual fidelity at depths of interest
    summary = []
    from collections import defaultdict

    buckets: dict[tuple, list[float]] = defaultdict(list)
    scene_buckets: dict[tuple, list[float]] = defaultdict(list)
    text_buckets: dict[tuple, list[float]] = defaultdict(list)
    for r in rows:
        if r["visual_fidelity"] is None:
            continue
        k = (r["concept"], r["condition"], r["level"])
        buckets[k].append(float(r["visual_fidelity"]))
        if r["scene_intact"] is not None:
            scene_buckets[k].append(float(r["scene_intact"]))
        if r["text_coverage_mean"] is not None:
            text_buckets[k].append(float(r["text_coverage_mean"]))

    for (cid, cond, level), vals in sorted(buckets.items()):
        summary.append(
            {
                "concept": cid,
                "condition": cond,
                "level": level,
                "n": len(vals),
                "visual_fidelity_mean": round(mean(vals), 4),
                "scene_intact_mean": round(mean(scene_buckets[(cid, cond, level)]), 4),
                "text_coverage_mean": round(mean(text_buckets[(cid, cond, level)]), 4),
            }
        )
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    with (RESULTS / "summary.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "concept",
                "condition",
                "level",
                "n",
                "visual_fidelity_mean",
                "scene_intact_mean",
                "text_coverage_mean",
            ],
        )
        w.writeheader()
        for r in summary:
            w.writerow(r)

    # Depth aggregates across concepts (the headline numbers)
    headline = []
    h_vis: dict[tuple, list[float]] = defaultdict(list)
    h_scene: dict[tuple, list[float]] = defaultdict(list)
    h_text: dict[tuple, list[float]] = defaultdict(list)
    for r in rows:
        if r["condition"] == "origin" or r["visual_fidelity"] is None:
            continue
        if r["level"] not in DEPTHS and r["level"] != 0:
            # still keep all levels in detail tables; headline uses DEPTHS plus all
            pass
        k = (r["condition"], r["level"])
        h_vis[k].append(float(r["visual_fidelity"]))
        if r["scene_intact"] is not None:
            h_scene[k].append(float(r["scene_intact"]))
        if r["text_coverage_mean"] is not None:
            h_text[k].append(float(r["text_coverage_mean"]))
    for (cond, level), vals in sorted(h_vis.items()):
        headline.append(
            {
                "condition": cond,
                "level": level,
                "n": len(vals),
                "visual_fidelity_mean": round(mean(vals), 4),
                "scene_intact_mean": round(mean(h_scene[(cond, level)]), 4),
                "text_coverage_mean": round(mean(h_text[(cond, level)]), 4),
            }
        )
    (RESULTS / "headline.json").write_text(json.dumps(headline, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-draw", action="store_true")
    parser.add_argument("--skip-judge", action="store_true")
    parser.add_argument("--max-workers", type=int, default=3)
    args = parser.parse_args()

    RESULTS.mkdir(parents=True, exist_ok=True)
    RENDER.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    state = load_state()
    already = float(state.get("cost_usd") or 0.0)
    client = OpenRouterClient(cost_cap_usd=COST_CAP_USD, log_path=str(LOGS / "api.jsonl"))
    # Resume should not forget spend already recorded in this process start;
    # cap still applies to additional spend plus we track session+prior separately.
    client.cost_usd = 0.0  # session cost; prior is in state
    effective_cap = max(0.05, COST_CAP_USD - already)
    client.cost_cap_usd = effective_cap

    print(
        f"start {now_iso()}  prior_cost=${already:.4f}  remaining_cap=${effective_cap:.4f}",
        flush=True,
    )

    try:
        # 1) CEO briefings (shared across conditions)
        for concept in CONCEPTS:
            for seed in SEEDS:
                text = run_ceo(client, state, concept, seed)
                print(
                    f"CEO {concept['id']} seed{seed}: {len(text)} chars, "
                    f"cov={state['ceo'][f'{concept['id']}|{seed}']['text_coverage_mean']:.2f}",
                    flush=True,
                )

        # 2) Chains
        for concept in CONCEPTS:
            for seed in SEEDS:
                ceo_text = state["ceo"][f"{concept['id']}|{seed}"]["text"]
                for cond in CONDITIONS:
                    print(f"CHAIN {concept['id']} seed{seed} {cond['id']}", flush=True)
                    run_chain(client, state, concept, seed, cond["id"], ceo_text)

        # 3) Drawings: origin ceiling + all 8 levels for every chain
        if not args.skip_draw:
            jobs = []
            for concept in CONCEPTS:
                for seed in SEEDS:
                    jobs.append(("origin", concept, seed, None, 0, concept["concept"]))
                    for cond in CONDITIONS:
                        key = f"{concept['id']}|{seed}|{cond['id']}"
                        levels = state["chains"][key]["levels"]
                        for lvl in levels:
                            jobs.append(
                                (
                                    "chain",
                                    concept,
                                    seed,
                                    cond["id"],
                                    lvl["level"],
                                    lvl["text"],
                                )
                            )

            pending = []
            for kind, concept, seed, cond, level, briefing in jobs:
                if kind == "origin":
                    key = f"{concept['id']}|{seed}|origin|L0"
                else:
                    key = drawing_key(concept["id"], seed, cond, level)
                existing = state["drawings"].get(key)
                if existing and existing.get("png") and Path(existing["png"]).exists():
                    continue
                pending.append((kind, concept, seed, cond, level, briefing, key))

            print(f"drawings to make: {len(pending)} / {len(jobs)}", flush=True)

            def _draw_job(item):
                kind, concept, seed, cond, level, briefing, key = item
                if kind == "origin":
                    rec = draw_one(client, concept, seed, "origin", 0, briefing, None)
                    rec["key"] = key
                else:
                    rec = draw_one(client, concept, seed, cond, level, briefing, None)
                return key, rec

            with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
                futs = [pool.submit(_draw_job, item) for item in pending]
                for fut in as_completed(futs):
                    key, rec = fut.result()
                    state["drawings"][key] = rec
                    state["cost_usd"] = already + client.cost_usd
                    save_state(state)
                    status = "ok" if rec.get("png") else f"FAIL {rec.get('error')}"
                    print(f"  draw {key}: {status}", flush=True)

        # 4) Judge every available PNG
        if not args.skip_judge:
            judge_jobs = []
            for key, draw in state["drawings"].items():
                if not draw.get("png") or not Path(draw["png"]).exists():
                    continue
                if key in state["judgements"] and state["judgements"][key].get("scores"):
                    continue
                concept = concept_by_id(draw["concept"])
                judge_jobs.append((key, concept, draw["png"]))
            print(f"judgements to make: {len(judge_jobs)}", flush=True)

            def _judge_job(item):
                key, concept, png = item
                return key, judge_one(client, concept, png, key, None)

            with ThreadPoolExecutor(max_workers=args.max_workers) as pool:
                futs = [pool.submit(_judge_job, item) for item in judge_jobs]
                for fut in as_completed(futs):
                    key, rec = fut.result()
                    state["judgements"][key] = rec
                    state["cost_usd"] = already + client.cost_usd
                    save_state(state)
                    print(
                        f"  judge {key}: fid={rec.get('fidelity')} intact={rec.get('scene_intact')} {rec.get('comment')}",
                        flush=True,
                    )

    except CostCapExceeded as exc:
        print(f"STOPPED: {exc}", flush=True)
        state["cost_usd"] = already + client.cost_usd
        save_state(state)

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
