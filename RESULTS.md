# Dev-set results

Local runs of this harness with the PLE kit (`eval/run.py`), graded by each task's official grader.

## Run 1 — 2026-12-04 · `minimal` starter · `google-cloud/gemini-3.8-flash`

| Task | Score | Time | Model requests | Constraints met (p) | Register recall |
|---|---|---|---|---|---|
| seismic-diaphragm-shear | **0.259** | 41 min | 124 | 0.65 | 0.53 (0 wrong rows) |
| wind-diaphragm-shear | **0.117** | 45 min | 114 | 0.29 | 0.44 (1 wrong row / 24) |
| **Mean (2 tasks)** | **0.188** | | | | |

Score per task: `0.4·p + 0.6·[all hard families pass]·O'`. The hard-family gate failed on both tasks, so the cost term paid 0.

**Observations**
- Constraint register was the largest loss: on seismic, 9 families passed in the design but did not count because their governing requirements were not registered.
- The agent stopped after ~45 min of a 6 h budget (no self-review loop).
- Reference (ple-bench.com dev leaderboard, 29 tasks × 3 runs): Gemini 3.8 Flash scores 0.19–0.30 across harnesses; best overall is Gemini 4 Neon at ~0.60.

**Next**
1. Switch `model_api` to `google-cloud/gemini-4-neon` and re-run these two tasks.
2. Harness: log every applied requirement into the register; add a verify/repair loop that uses the remaining time.
3. Full 29-task dev run.

Artifacts for this run are in `artifacts/` (see `artifacts/manifest.json`).
