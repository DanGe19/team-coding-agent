# Vision sample runs

Three recorded runs of the vision gate (feature 2), kept small so that the dashboard's
vision card can be built and tried without running the agent. They are real runs from the
vision experiment (Haiku 4.5, 2026-12-04 to 2026-12-06), copied from `experiments/runs/`,
which is not in the repository.

Each folder is laid out like a run folder, so the dashboard (on `main`) finds it:

    python -m waa.dashboard experiments/samples/vision_runs

| folder | case | reviews | verdicts | sent back | screenshots |
|---|---|---|---|---|---|
| `vbug_02_kanban__vision_haiku__r1` | passes at the first review | 1 | pass | 0 | 2 |
| `vbug_02_kanban__vision_haiku__r2` | sent back once, then passes | 2 | fail, pass | 1 | 5 |
| `vbug_10_tetris__vision_haiku__r2` | sent back twice, still open at the end | 3 | fail, fail, fail | 2 | 6 |

The two kanban runs are the same task (`targets/vbug_02_kanban`: the buttons of a card sit
on top of its title). In r1 the agent had fixed it before the first review. In r2 it had
not: the review named the covered titles, the agent was sent back, and the second review
passed. Compare `r1_board_1280_1.png` and `r2_board_1280_1.png` in that folder.

In the tetris run every review reported the same page error and the agent never repaired
it, so the run ended after the two allowed send-backs with the issue open.

## What is in a folder

- `.waa/events.jsonl`: the event log of the whole run (see `docs/EVENTS.md`). The vision
  events are `screenshot` (one for each image) and `visual_check` (one for each review).
- `.waa/shots/`: the screenshots, named `r{check}_{view}_{width}_{tile}.png`. `check` is
  the number of the review, `width` the viewport width in pixels, and `tile` counts the
  pieces of a page that is taller than one image. The `path` of a `screenshot` event and
  the `shots` list of a `visual_check` event are relative to the run folder.
- `.waa/vision.json`: the gate's summary of the run (`checks`, `rounds`, `first_verdict`,
  `final_verdict`, and `history` with the issues of every review).
- `.waa/usage.json`: tokens and cost. The entry with `"role": "vision"` is the critic.
- `.waa/config.json`: the configuration the run used.

In a `visual_check` event, `verdict` is `pass` or `fail`, `rejected` says whether the agent
was sent back, and `issues` lists what the critic found. Only an issue with
`"severity": "high"` sends the agent back, which is why the second kanban review passes
with two medium issues.

## Results of these runs

| folder | visible tests | hidden tests | visual tests | turns | cost (list price) | of that, the critic |
|---|---|---|---|---|---|---|
| `vbug_02_kanban__vision_haiku__r1` | 8 of 8 | 15 of 15 | 4 of 4 | 35 | $0.66 | $0.016 |
| `vbug_02_kanban__vision_haiku__r2` | 8 of 8 | 15 of 15 | 4 of 4 | 39 | $0.70 | $0.033 |
| `vbug_10_tetris__vision_haiku__r2` | 26 of 26 | none | 0 of 3 | 57 | $3.47 | $0.060 |

## What was left out or changed

- Left out: the app the agent wrote, `node_modules`, `agent.log` and the test reports. The
  dashboard's final score card therefore has nothing to show for these folders; the test
  results are in the table above.
- Changed: `events.jsonl` named the run folder by its absolute path in three places in each
  file. Those were cut to paths relative to the run folder. Nothing else was edited.
