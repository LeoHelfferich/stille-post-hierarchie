# Stille Post durch die Hierarchie

An LLM experiment: how much of an image idea survives when a briefing is passed down eight levels of an org chart, and does asking back help? Short answer from run 2: asking the **source** helps a lot, asking your **direct boss** barely helps.

All agents (CEO, every role in the chain, the drawer and the judge) are LLM calls. Prompts and role descriptions are in German.

![Two layer stacks: ask the boss vs. ask the source](run2/gifs/keynote_layers_v2.gif)

## Setup

1. **Image concept** (level 0). Three motifs, each with a checklist of required elements:
   - *Ente*: a yellow duck with a silver jetpack flies over a blue puddle, orange sunset (5 elements)
   - *Leuchtturm*: red-white lighthouse on a rock, yellow sailboat, keeper with blue cap waving, starry sky (6 elements)
   - *Kurier*: bike courier with orange helmet delivers a huge blue cube over cobblestones, black cat on the cube, snow (6 elements)
2. **Chain** (levels 1 to 8): Geschäftsführung (CEO) → Bereichsleitung → Abteilungsleitung → Gruppenleitung → Teamleitung → Tech Lead → Senior Engineer → Entwickler/in. Each role rewrites the briefing in its own words for the next level, through its own lens and priorities (`run2/config.py`, `ROLES`).
3. **Drawer**: turns a briefing into a single SVG (rendered to PNG with CairoSVG). Levels 0, 1, 3, 5 and 8 are drawn. Level 0 is the original concept drawn directly, as a reference.
4. **Judge**: a vision model scores each required element in the PNG (1 present, 0.5 partial, 0 absent). *Visual fidelity* = mean over the checklist. It also rates `scene_intact`. A synonym-based text coverage of the briefing is computed without an LLM.

### Conditions

| id | meaning |
|---|---|
| `plain` | no ask-back, each level just passes the briefing on |
| `ask_above` | each level (2 to 8) asks exactly one question to the level directly above; that level answers only from its own briefing |
| `ask_source` | each level (2 to 8) asks exactly one question to the CEO, who knows the original concept |

All three conditions start from the same CEO briefing per motif and seed.

## Pilot (`pilot/`)

- Models via OpenRouter: chain `google/gemini-2.5-flash-lite`, drawer and judge `google/gemini-2.5-flash`.
- Conditions `plain` and `ask_above` only, 3 motifs × 2 seeds (n = 6), no hard word limit.
- Result: the hypothesis "asking your boss saves the picture" did **not** hold. At level 8, `ask_above` won 2 of 6 pairs and lost 4, mean difference −0.11. Mean visual fidelity at level 8: plain 0.57, ask_above 0.46.
- Lessons: the briefings were too long, so the motif words survived and we mostly measured drawing noise; the level above only knows its own briefing. Cost 0.89 USD. Details: `pilot/results/PILOT_REPORT.md` (German).

## Run 2 (`run2/`)

Stricter protocol:

- CEO briefing at most 80 words, from level 2 on at most 30 words, and every role is told to prioritise and drop what it considers secondary.
- Drawer at temperature 0 with a "draw literally, add nothing" instruction.
- New third condition `ask_source`.
- 3 motifs × 5 seeds = n = 15 per condition.
- All roles on `grok-4.7` via the xAI API (`https://api.x.ai/v1`), `reasoning_effort = low`. Chain temperature 0.9, drawer and judge 0.

### Results

Mean visual fidelity (share of required elements visible in the drawing), n = 15 each:

| level | plain | ask_above | ask_source |
|---:|---:|---:|---:|
| 1 (CEO) | 98 % | 98 % | 98 % |
| 3 | 66 % | 66 % | 84 % |
| 5 | 55 % | 59 % | 81 % |
| 8 | 46 % | 55 % | 79 % |

Paired comparison at level 8 against `plain` (same CEO briefing):

- `ask_source`: 11 wins, 3 ties, 1 loss
- `ask_above`: 6 wins, 3 ties, 6 losses

Per motif, level 8 (plain / ask_above / ask_source): Ente 68 / 84 / 90 %, Leuchtturm 33 / 40 / 68 %, Kurier 37 / 40 / 78 %. The direction holds for all three motifs.

![Fidelity vs. level](run2/charts/fidelity_vs_level.png)

Total cost of run 2: **4.89 USD** (`run2/results/cost.json`).

### Caveats

- Small n (15 per condition, 3 motifs). A clear signal, not proof.
- Large spread (standard deviation at level 8 between 0.21 and 0.37). One Leuchtturm run (seed 2) collapses to ≤ 25 % in all three conditions.
- The judge is an LLM (same model family as the drawer). Level 0 (original concept drawn directly) scores 0.75 to 1.0, so the drawer/judge pair itself is not perfect.
- In `ask_source` every level gets one answer from someone who knows the original. That is the point of the condition, but it also means more information flows in.
- The GIFs and morph sheets show the clearest example (Kurier, seed 4), not an average.

## Repository layout

```
pilot/                 pilot code (OpenRouter / Gemini) + results, renders, contact sheets
run2/                  run 2 code (xAI / grok-4.7)
  results/             headline.json, headline_flat.csv, all_rows.csv/json, summary.json, cost.json, state.json
  charts/              fidelity_vs_level.png/.pdf
  contact_sheets/      morph rows, finals, level-8 grids per motif and seed
  render/              every SVG + PNG: <motif>/<condition>/seed<n>/levelNN
  gifs/                keynote_layers_v2.gif, morph_plain_vs_source_v2.gif, drawing_strokes.gif
  gifs/src/            HTML templates + Playwright capture script for the GIFs
```

The aborted first attempt of run 2 on Gemini is not part of this repository.

## Reproduce

API keys are read from environment variables only. Never put them in files.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# run 2 (xAI)
export XAI_API_KEY=...            # your own key
cd run2
python run.py --max-workers 2     # resumes: finished chains, drawings and judgements are skipped
python make_sheets.py
python make_chart.py

# pilot (OpenRouter)
export OPENROUTER_API_KEY=...
cd ../pilot
python run_pilot.py --max-workers 1
python make_sheets.py
```

Because `state.json` is included, `run.py` will skip everything that is already done. Delete `run2/results/state.json` and `run2/render/` for a fresh run. A cost cap (`COST_CAP_USD` in `run2/config.py`, default 5 USD) stops the run before it gets expensive. LLM outputs are not deterministic, so a fresh run gives different drawings and somewhat different numbers.

The GIFs need Playwright, Google Chrome and ffmpeg (`run2/gifs/src/capture.py`).

## License

MIT, see `LICENSE`.

## Run Neon (`run-neon/`)

Same protocol and prompts as run 2, different chain model.

- Chain (all roles) and drawer: Gemini 4 Neon, effort *medium*, via the Antigravity CLI (`run-neon/agy_client.py`). Judge: `grok-4.7` via the xAI API at temperature 0, so both runs are scored by the same judge.
- 3 motifs × 5 runs = 15 runs per condition, levels 1, 3, 5 and 8 drawn and judged. 45 chains, 195 drawings, 195 judgements.
- Visual fidelity (mean, n = 15):

| condition | L1 | L3 | L5 | L8 | run 2 (grok-4.7) L8 |
|---|---|---|---|---|---|
| `plain` | 99 % | 48 % | 47 % | 44 % | 46 % |
| `ask_above` | 99 % | 62 % | 59 % | 49 % | 55 % |
| `ask_source` | 99 % | 77 % | 85 % | 90 % | 79 % |

- Paired at level 8: `ask_source` beats `plain` in 14 of 15 runs (1 tie, 0 losses) and `ask_above` in 14 of 15 (1 tie, 0 losses). Details: `run-neon/analysis/comparison.txt`.
- Caveats: the CLI does not expose seed or temperature, so "seed" is only a run index and the drawer does not run at temperature 0. The Neon CEO briefings average 64 words vs 37 for grok-4.7 (limit 80 for both). 15 runs per condition is small and the spread is large.
- `run-neon/post-images/` holds the infographics used for the write-up.
