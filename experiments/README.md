# Experiments

Ablation study: same tasks, different feature flags, several repeats, hidden tests.

```
experiments/
├── run_experiments.py   batch runner (one row per run → results/results.csv)
├── summarize.py         per-(target, setting) means → markdown table
├── hidden_tests/<target>/   tests the agent never sees (ui.test.js / api.test.js), optional
├── runs/                one working copy per run (git-ignored)
└── results/             results.csv, results.jsonl, runner.log (commit these)
```

## Run

```bash
export AWS_BEARER_TOKEN_BEDROCK=...
python experiments/run_experiments.py --targets chat_room --settings baseline team --repeats 3
python experiments/summarize.py
```

Settings: `baseline`, `team`, `vision`, `memory`, `all` (flags in `SETTINGS` inside the runner).
Re-running resumes: finished rows in results.csv are skipped. `--force` redoes them.
`--dry-run` uses the mock LLM to check the pipeline without spending anything.

## Columns in results.csv

| column | meaning |
|---|---|
| visible_passed / _failed | tests shipped with the target (the agent saw them) |
| hidden_passed / _failed | tests from `experiments/hidden_tests/<target>/` |
| total_tokens, cost_usd | from `.waa/usage.json` (cost is an estimate) |
| tool_calls, tool_errors | from `events.jsonl` |
| plan_tasks, review_rounds, review_rejects | team mode only |
| wall_sec | agent run time (excludes evaluation) |

## Long-term memory

**Learning curve:** one store that starts empty and grows over a fixed task order, against memory off.

```bash
python experiments/run_memory_curve.py --sequence kanban pixel_board park_waits room_booking --repeats 2
```
Writes `results/memory_curve.csv` (`step`, the columns above, `lessons_used`, `lessons_stored`) and the stores in
`results/memory_stores/`. `--settings memory` skips the memory-off runs.

**Transfer / ablation:** `run_experiments.py` settings `memory` and `all` read a frozen store, so every repeat starts
from the same lessons. Build it from tasks that are not in the evaluation, then run:

```bash
python experiments/run_memory_curve.py --sequence chat_room snake --settings memory --repeats 1 \
    --results-dir experiments/runs/memory_train
mkdir -p experiments/memory
cp experiments/runs/memory_train/memory_stores/r1.json experiments/memory/frozen.json   # commit this file
python experiments/run_experiments.py --targets kanban pixel_board --settings baseline memory --repeats 2
```
Without a store the runner refuses these settings. `lessons_used` is in `results.jsonl` only; `results.csv` keeps its
original columns.

## Adding a hidden test set

Create `experiments/hidden_tests/<target>/` with `ui.test.js` (Playwright, server on :3000)
and/or `api.test.js` (Jest + Supertest, `require('../../index')`). Keep them out of `targets/`.


## One-shot baseline and requirement coverage (added 2026-12-06)

`--settings oneshot` runs the *LLM-only* baseline used by Donato et al. 2026: one call, the whole
project in a single response (`<file>` blocks), no tools, no tests, no second turn. The harness only
writes the files and runs `npm install`. Comparing `oneshot` vs `baseline` vs `team` separates the
gain of *iterating with tools* from the gain of *role division*.

`experiments/coverage.py` adds a secondary metric: the fraction of atomic requirements (extracted
once per task into `experiments/requirements/<task>.json`, human-reviewed) that an LLM judge finds
implemented in the run's source. It is a reading-based metric and therefore weaker than the hidden
tests; report it alongside, never instead.

```bash
python experiments/coverage.py extract shop_ops                    # once; review the JSON
python experiments/coverage.py judge-all shop_ops --update-results # adds req_* columns to results.*
```
