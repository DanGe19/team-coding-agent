# Team notes (EN.601.727 final project)

Team: Kaicheng Cao, Weichao Huang, Jung Yoon, Jingyang Chen

This repo starts from Jingyang's Assignment 3 solution (WAA, the Web-App Agent;
report and logs in docs/hw3/, apps it built in experiments/reference/hw3_built/) and grows into the
final project: planner/coder/reviewer team, vision loop, long-term memory, dashboard.

## Setup

```bash
bash scripts/setup.sh              # venv, python deps, playwright chromium
source .venv/bin/activate
export AWS_BEARER_TOKEN_BEDROCK=...
```

Node.js 18+ and npm are required. `bash scripts/validate_reference.sh <task>` runs every
visible and hidden test of a new task against its reference solution (API + UI).

## Tests (HW3 Parts 1 & 2)

| File | Tests | Status |
|---|---|---|
| tests/test_fs_mock_agent.py | 26 | pass |
| tests/test_todo_mock_agent.py | 18 | pass |
| tests/test_server_mock_agent.py | 8 | pass (runs npm install) |
| tests/test_testing_tools.py | 10 | pass (installs Playwright) |
| tests/test_team_mock.py | 4 | pass (team mode, mock LLM) |
| tests/test_events.py | 3 | pass (event stream) |
| tests/test_dashboard.py | 12 | pass (dashboard server, demo runs, final score from test reports, vision screenshots, page numbers via Node; no browser) |
| tests/test_memory.py | 29 | pass (long-term memory, mock LLM) |

Run one with `python tests/<file>.py`.

## Integration contract

All features talk through the event stream `.waa/events.jsonl`.
Read **docs/EVENTS.md** before writing code for the dashboard, memory or vision.
`python -m waa.events <target>` prints a readable timeline of a run.

## Dashboard (mission control)

Watch a run live. The dashboard does not start by itself: it runs in its own terminal, next to `waa`.

```bash
mkdir -p experiments/runs && cp -R targets/kanban experiments/runs/kanban-live   # working copy (why: below)
python -m waa.dashboard experiments/runs --open                # terminal 1: opens http://127.0.0.1:8765/
waa --working-dir experiments/runs/kanban-live --team          # terminal 2: needs AWS_BEARER_TOKEN_BEDROCK
```
Start the dashboard on the parent folder, `experiments/runs`. It lists every recorded run below it in
the **Folder** dropdown, so one dashboard covers all your runs and you never restart it for a new task.
A new run's folder appears a few seconds after its first event. The page opens on the most recently
active folder and then stays on the folder it is showing, so pick the new run from the dropdown
(the first run ever recorded is selected for you). It updates every second.

Work in a copy, not in `targets/<task>`: `waa` builds the app inside its working
dir, and `run_experiments.py` copies everything in `targets/<task>` except logs, usage files and
`node_modules` into each experiment run, so leftover app files would give later runs a head start.
`experiments/runs/` is gitignored.

Other ways to start it:

```bash
python -m waa.dashboard experiments/runs/kanban-live   # one run folder only (same folder as `waa --working-dir`);
                                                       # nothing else in the dropdown, good for a demo or recording
python -m waa.dashboard                                # every recorded run below the current directory
python -m waa.dashboard --demo --open                  # synthetic one-shot run, then a team run; no API key needed
```
`--port` changes the port and `--help` lists every option. While `run_experiments.py` is running, each
new run appears in the Folder dropdown the same way.

Replay needs no extra step. Every `waa` run records itself by appending each event to
`.waa/events.jsonl` as it happens, and everything but the Final score card and the Vision card's images is drawn from that file alone: the live view reads it
as it grows, and Play or the scrubber redraws from the same events up to a chosen point. Any folder
that still has its `events.jsonl` can be replayed later, on any machine (keep `.waa/shots/` with it for the
screenshots). An event type the page does not know yet appears in the timeline as a plain row.

What the page shows for each feature:

- **Reviewer v2**: under each task, every review round lists its spec checks (pass or fail, the method,
  the evidence). A review that returned no verdict is marked, and the tiles count checks and missing verdicts.
- **Per-role models**: the header names the model next to the run picker (each distinct one if roles differ;
  hover for the full id per role). The cost panel names it too, once if every role used the same one, per role if not.
- **One-shot mode**: the run is labelled one-shot in the Run list. Its cost and tokens appear when the run
  ends, because one-shot reports usage only in `run_end`.
- **Memory**: a Memory card (only for runs with memory on) lists the lessons given to the run and the
  lessons learned from it; the lesson-writing call has its own row in the cost panel.
- **Hidden tests**: a Final score card shows hidden and visible tests passed (API and UI), with the name and
  first error lines of each failing test. Details below.
- **Vision**: a Vision card (only for runs with the vision gate on) lists each review: passed or failed, whether
  the agent was sent back, the screenshots the critic saw, and its issues with their severity. Click a
  screenshot to see it at full size; Previous, Next or the arrow keys step through every screenshot of the
  run, which is how to compare before and after. The critic's tokens and cost are counted in the totals and
  have their own `vision` row in the cost panel; they come from `visual_check.usage`, the only place they are
  reported. The gate writes `screenshot` and `visual_check` events with the agent's role; the timeline shows
  them as `vision`, since the agent does neither, and its Vision checkbox filters them. During a live run the screenshots appear before the review's
  verdict does.
- **List price**: when a run used the prompt cache, its costs include the cache discount. The Cost tile and
  the cost panel then also give the list price (`uncached_cost_usd`: the same tokens without the cache), in
  total and per role, which is the figure to compare with runs made without the cache. It appears when the
  agent run ends, because single model calls do not report it.

**Final score.** The Tests card shows only what the agent ran itself. The hidden tests are run afterwards, by
`experiments/run_experiments.py` (every experiment run) or by hand for a folder you ran yourself:

```bash
python experiments/evaluate_dir.py experiments/runs/kanban-live kanban   # task name needed: the folder is not named kanban__...
```
Either one leaves the test runners' reports in the run folder (`.waa/jest_report_{visible,hidden}.json`,
`.waa/pw_report_{visible,hidden}.json`, and `.waa/pw_report_visual.json` for a vision task). The dashboard
only reads those files; it never runs a test, and scoring writes no events. The card picks the score up
within a few seconds, and its counts are the ones in `results.csv`. Four cases it points out:

- *Not scored yet*: the card shows the exact command for that folder. Score while no agent is running: the
  scorer uses port 3000 and stops other `node index.js` servers.
- *Nothing to score*: the folder has the record of a run but not the app (no `package.json`), as the
  sample runs in `experiments/samples/` do. The card says so and shows no command, since the scorer would
  run nothing there.
- *Out of date*: the folder has events newer than the score (the agent ran there again).
- *A test file could not run* (for example the app fails to load): the runner counts that as 0 passed and
  0 failed, so the card says so and gives the reason.

The score belongs to the folder, so with several runs in one folder it is the score after the latest one.
In `--demo` the score is made up and the card says so.

The demo covers the first five, so each can be checked without a key. Vision needs real screenshots, so
check it on recorded runs: `python -m waa.dashboard experiments/samples/vision_runs` (three sample runs
that come with the vision feature).

Code: `waa/dashboard/` (`server.py` serves and tails, and hands out images from a run's `.waa/shots/` only, `static/model.js` turns events into numbers,
`static/app.js` draws them, `score.py` reads the scorer's test reports, `demo.py` writes the synthetic runs). No extra dependencies, no build step,
and no changes to the agent: the server tails the file from its own process. `tests/dashboard_model_check.mjs`
checks `model.js` with Node; `tests/test_dashboard.py` runs it and skips that one test if Node is missing.

## Team mode (planner / coder / reviewer)

```bash
waa --working-dir targets/chat_room --team --debug
# or set "team": {"enabled": true} in .waa/config.json
```
Outputs: `.waa/logs/<role>_t<task>_r<round>.log`, `.waa/team_summary.json`, `.waa/usage.json`.

Team config keys (all optional): `max_review_rounds` (3), `planner_max_turns`, `coder_max_turns`, `reviewer_max_turns`,
`planner_model` / `coder_model` / `reviewer_model` (Bedrock ids; default = top-level `model`), `reviewer_version` (1 or 2).

**Reviewer v1** reads files and runs the coder's tests; no verdict = APPROVE.
**Reviewer v2** (`"reviewer_version": 2`) also gets `npm.install` and `http.request`, must list the spec rules it
verified as `checks` with evidence, is downgraded to REJECT if any check fails, gets one extra no-tools call when it
runs out of turns, and no verdict = REJECT. Experiment settings: `team_v2`, `team_haiku_v2`, `team_mixed_v2`.

## Long-term memory

```json
"memory": {"enabled": true, "store": "~/.waa/memory.json", "top_k": 5, "learn": true}
```
in `.waa/config.json` (off by default; works with and without `--team`). Before a run, up to `top_k` lessons that fit
the instruction go into the system prompt. After a run, one extra LLM call turns a digest of `events.jsonl` (failures,
reviewer rejections, steps that enlarged the context) into at most 5 new lessons. The store is one JSON file outside
the working dir; open it to read, edit or delete lessons. `"learn": false` reads lessons without writing any.
Code: `waa/memory.py`. Experiments: see experiments/README.md; results: docs/MEMORY_RESULTS.md (`python experiments/plot_memory.py` redraws the charts).

## Benchmark tasks

| target | source | visible tests | hidden tests |
|---|---|---|---|
| chat_room | HW3 | tests/ | — (todo) |
| tetris | HW3 | tests/m1_core, m2_rules, m3_leaderboard | — (todo) |
| snake | HW3 (Jingyang's custom task, "Portal Snake") | tests/ | — (todo) |
| kanban | new | 5 api + 3 ui | 8 api + 7 ui in experiments/hidden_tests/kanban |
| park_waits | new | 5 api + 3 ui | 10 api + 7 ui in experiments/hidden_tests/park_waits |
| nba_standings | new | 5 api + 3 ui | 12 api + 7 ui in experiments/hidden_tests/nba_standings |
| pixel_board | new | 5 api + 3 ui | 8 api + 7 ui in experiments/hidden_tests/pixel_board |
| room_booking | new | 5 api + 3 ui | 36 api + 7 ui in experiments/hidden_tests/room_booking |
| order_flow | new | 8 api + 3 ui | 21 api + 6 ui in experiments/hidden_tests/order_flow |
| shop_ops | new | 8 api + 3 ui | 31 api + 6 ui in experiments/hidden_tests/shop_ops |
| shop_ops_xl | new | 9 api + 3 ui | 45 api + 9 ui in experiments/hidden_tests/shop_ops_xl |

What each new task stresses: kanban = CRUD + ordering invariants; park_waits = tick-based
state machine + map/visual layout; nba_standings = derived statistics + tie-break rules;
pixel_board = undo/redo history + flood fill + pixel geometry.

Reference solutions for new tasks live in `experiments/reference/` (never shown to the agent).

## Running the agent

```bash
export AWS_BEARER_TOKEN_BEDROCK=...
waa --working-dir targets/chat_room --debug
```
