# Vision loop: results

Results of the vision experiment (feature 2), run from 2026-12-04 to 2026-12-06. The run
folders are in `experiments/runs/`, which is not in the repository; three of them are kept as
samples in `experiments/samples/vision_runs/`.

| file | what it is |
|---|---|
| `table.md` | Baseline against vision on 21 tasks, 3 runs for each task and arm (126 runs): bugs fixed, hidden tests, tokens, cost, and what the gate did |
| `results.csv` | One row per run, as `experiments/run_experiments.py` writes it. 130 rows: the 126 finished runs, and 4 attempts that stopped at the daily token limit (status `failed`) and were run again |
| `critic_bench.md` | The critic measured on its own, with no agent: 16 pages (10 with a planted defect, 6 clean), 3 conditions, 3 repeats, 144 reviews |

## The short version

- Visual-bug tasks (`vbug_01..10`): the baseline fixed 23 of 30, vision 27 of 30. With 30 runs
  in each arm this difference is not statistically significant (Fisher's exact test, p = 0.30).
- Functional-bug tasks (`bugfix_*`): 9 of 9 in both arms. The gate did not get in the way.
- Build tasks: no consistent effect on the hidden tests, and a vision run costs more because
  the agent takes extra turns after it is sent back.
- Critic on its own: with screenshots and the layout report it flagged 23 of 30 defect pages
  and 6 of 18 clean pages.

## How to read the tables

- The two arms are the settings `baseline_haiku` and `vision_haiku`. Until the first review a
  vision run is the same process as a baseline run.
- `cost_usd` is the list price of the tokens without the prompt cache, so that all runs
  compare. 101 of the runs used the prompt cache (same prompts, same model);
  `billed_cost_usd` is what those runs cost with it.
- `room_booking`, baseline: the agent produced no app in all three runs, because it wrote
  its tool calls in a form the agent could not read. This is a weakness of the base agent
  with this model and not an effect of the gate, so it should not be counted for vision.
- `chat_room`: all six runs ended at the turn limit, so the gate never ran there.
- `chat_room`, `snake` and `tetris` have no hidden tests. Their build rows show the visible
  tests, which the agent could run itself.
- `visual_passed` and `visual_failed` are the checks of a visual-bug task's hidden visual
  oracle (`experiments/hidden_tests/vbug_*/visual/`).

## How they were made

    python experiments/run_experiments.py --settings baseline_haiku vision_haiku --repeats 3 \
        --targets <task> ... --results-dir experiments/runs/vision_results [--prompt-cache]

    python experiments/tools/vision_table.py --results experiments/results/vision/results.csv \
        --runs-dir experiments/runs --out experiments/results/vision/table.md

    python experiments/tools/critic_bench.py run --set bench --repeats 3
    python experiments/tools/critic_bench.py table --set bench

`vision_table.py` also reads each vision run's `.waa/vision.json` for the "sent back" and
"last verdict" columns, so the table can only be rebuilt where the run folders are.
`critic_bench.md` is for the critic version `1af05d5d` recorded in
`experiments/critic_frozen.json`.
