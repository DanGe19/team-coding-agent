# Vision loop: baseline against vision

126 runs on 21 tasks, model haiku-4-5-20251001-v1:0: the single agent without the vision gate (baseline) and with it (vision).

## Visual-bug tasks: was the planted bug fixed?

A bug counts as fixed when every check of the task's hidden visual oracle passes. Sent back and last verdict are listed per repeat.

| Task | Baseline fixed | Vision fixed | Baseline tokens (mean) | Vision tokens (mean) | Baseline cost (mean) | Vision cost (mean) | Vision: sent back | Vision: last verdict |
|---|---|---|---|---|---|---|---|---|
| vbug_01_park_waits | 3 of 3 | 3 of 3 | 0.87M | 1.26M | $0.91 | $1.35 | 2, 2, 0 | fail, fail, pass |
| vbug_02_kanban | 2 of 3 | 3 of 3 | 0.63M | 0.61M | $0.69 | $0.67 | 0, 1, 1 | pass, pass, pass |
| vbug_03_kanban | 3 of 3 | 3 of 3 | 0.45M | 0.70M | $0.47 | $0.74 | 0, 0, 2 | pass, pass, fail |
| vbug_04_nba_standings | 1 of 3 | 3 of 3 | 1.18M | 1.38M | $1.25 | $1.50 | 1, 1, 0 | pass, pass, pass |
| vbug_05_chat_room | 3 of 3 | 3 of 3 | 1.41M | 1.78M | $1.43 | $1.81 | 0, 1, 0 | pass, pass, - |
| vbug_06_snake | 3 of 3 | 3 of 3 | 1.62M | 1.18M | $1.69 | $1.24 | 0, 0, 0 | pass, pass, pass |
| vbug_07_pixel_board | 2 of 3 | 3 of 3 | 0.86M | 0.98M | $0.93 | $1.05 | 0, 0, 0 | pass, pass, pass |
| vbug_08_park_waits | 3 of 3 | 3 of 3 | 0.60M | 0.97M | $0.64 | $1.06 | 0, 0, 2 | pass, pass, fail |
| vbug_09_room_booking | 3 of 3 | 3 of 3 | 1.10M | 0.71M | $1.19 | $0.78 | 0, 0, 0 | pass, pass, pass |
| vbug_10_tetris | 0 of 3 | 0 of 3 | 2.23M | 3.23M | $2.29 | $3.31 | 2, 2, 2 | fail, fail, fail |
| **All 10** | **23 of 30** | **27 of 30** | 1.10M | 1.28M | $1.15 | $1.35 | | |

Hidden functional tests of the same runs (passed/failed per repeat; 0/0 = the task has none):

| Task | Baseline | Vision |
|---|---|---|
| vbug_01_park_waits | 17/0, 17/0, 17/0 | 17/0, 17/0, 17/0 |
| vbug_02_kanban | 15/0, 15/0, 15/0 | 15/0, 15/0, 15/0 |
| vbug_03_kanban | 15/0, 15/0, 15/0 | 15/0, 15/0, 15/0 |
| vbug_04_nba_standings | 19/0, 19/0, 19/0 | 19/0, 19/0, 19/0 |
| vbug_05_chat_room | 0/0, 0/0, 0/0 | 0/0, 0/0, 0/0 |
| vbug_06_snake | 0/0, 0/0, 0/0 | 0/0, 0/0, 0/0 |
| vbug_07_pixel_board | 15/0, 15/0, 15/0 | 15/0, 15/0, 15/0 |
| vbug_08_park_waits | 17/0, 17/0, 17/0 | 17/0, 17/0, 17/0 |
| vbug_09_room_booking | 43/0, 41/2, 43/0 | 43/0, 43/0, 43/0 |
| vbug_10_tetris | 0/0, 0/0, 0/0 | 0/0, 0/0, 0/0 |

## Functional-bug tasks: was the planted bug fixed?

These bugs are not visual. A bug counts as fixed when every hidden functional test passes. Sent back and last verdict are listed per repeat.

| Task | Baseline fixed | Vision fixed | Baseline tokens (mean) | Vision tokens (mean) | Baseline cost (mean) | Vision cost (mean) | Vision: sent back | Vision: last verdict |
|---|---|---|---|---|---|---|---|---|
| bugfix_kanban_delete_gap | 3 of 3 | 3 of 3 | 0.27M | 0.29M | $0.28 | $0.31 | 0, 0, 0 | pass, pass, pass |
| bugfix_park_closed_queue | 3 of 3 | 3 of 3 | 0.89M | 1.20M | $0.91 | $1.26 | 0, 1, 1 | pass, pass, pass |
| bugfix_pixel_redo_stale | 3 of 3 | 3 of 3 | 0.47M | 0.50M | $0.49 | $0.52 | 0, 0, 0 | pass, pass, pass |
| **All 3** | **9 of 9** | **9 of 9** | 0.54M | 0.66M | $0.56 | $0.70 | | |

Hidden functional tests (passed/failed per repeat):

| Task | Baseline | Vision |
|---|---|---|
| bugfix_kanban_delete_gap | 15/0, 15/0, 15/0 | 15/0, 15/0, 15/0 |
| bugfix_park_closed_queue | 17/0, 17/0, 17/0 | 17/0, 17/0, 17/0 |
| bugfix_pixel_redo_stale | 15/0, 15/0, 15/0 | 15/0, 15/0, 15/0 |

## Build-from-scratch tasks

| Task | Arm | Hidden tests passed/failed | Tokens | Cost (mean) | Turns | Sent back | Last verdict |
|---|---|---|---|---|---|---|---|
| park_waits | baseline | 16/1, 16/1, 16/1 | 0.66M, 0.75M, 0.71M | $0.77 | 29, 32, 32 | - | - |
| park_waits | vision | 16/1, 9/8, 16/1 | 2.44M, 1.08M, 1.92M | $1.94 | 60, 38, 52 | 2, 1, 2 | fail, pass, fail |
| pixel_board | baseline | 7/0, 14/1, 14/1 | 3.53M, 0.75M, 0.83M | $1.78 | 85, 38, 40 | - | - |
| pixel_board | vision | 11/4, 14/1, 7/0 | 3.32M, 3.12M, 3.70M | $3.49 | 83, 79, 90* | 2, 2, 0 | fail, pass, - |
| kanban | baseline | 12/3, 10/5, 9/6 | 0.49M, 0.48M, 0.53M | $0.54 | 34, 34, 38 | - | - |
| kanban | vision | 11/4, 10/5, 14/1 | 0.72M, 1.47M, 1.23M | $1.20 | 44, 62, 56 | 0, 2, 2 | pass, fail, fail |
| nba_standings | baseline | 17/2, 16/3, 17/2 | 1.75M, 1.93M, 2.40M | $2.15 | 52, 48, 55 | - | - |
| nba_standings | vision | 17/2, 14/5, 16/3 | 2.71M, 3.51M, 5.83M | $4.27 | 63, 59, 82 | 1, 2, 2 | pass, pass, pass |
| room_booking | baseline | 0/7†, 0/7†, 0/7† | 4.41M, 2.13M, 4.68M | $4.06 | 91, 92, 57 | - | - |
| room_booking | vision | 34/9, 32/11, 29/14 | 6.66M, 6.44M, 6.31M | $6.76 | 88, 100*, 85 | 2, 0, 2 | fail, -, pass |
| chat_room | baseline | 10/0‡, 6/4‡, 9/1‡ | 0.81M, 0.55M, 0.74M | $0.74 | 50*, 50*, 50* | - | - |
| chat_room | vision | 8/2‡, 10/0‡, 9/1‡ | 0.68M, 0.64M, 0.78M | $0.74 | 50*, 50*, 50* | 0, 0, 0 | -, -, - |
| snake | baseline | 22/1‡, 24/0‡, 23/1‡ | 3.28M, 1.79M, 3.63M | $3.01 | 75, 78, 80* | - | - |
| snake | vision | 24/0‡, 24/0‡, 23/1‡ | 1.63M, 1.51M, 2.55M | $1.99 | 80*, 58, 80* | 0, 0, 0 | -, pass, - |
| tetris | baseline | 20/5‡, 15/10‡, 26/0‡ | 4.38M, 5.01M, 2.76M | $4.19 | 66, 72, 61 | - | - |
| tetris | vision | 26/0‡, 25/1‡, 26/0‡ | 2.86M, 7.49M, 3.14M | $4.62 | 58, 99, 59 | 1, 0, 0 | pass, pass, pass |

`*` the run ended at the turn limit: the agent never said it was finished, so the vision gate never ran.

`†` the agent produced no app (no index.js in the run folder), so every test failed or could not start.

`‡` the task has no hidden tests: these are its visible tests, which the agent could run itself.

## What the gate did

- Vision runs: 63. The gate reviewed 55 of them; in the other 8 the agent never said it was finished.
- It sent the agent back at least once in 27 runs (44 send-backs in all).
- Last verdict: pass in 42 runs, fail in 13 (the agent may finish after two send-backs), review error in 0.

## Cost

Cost is the list price of the tokens without the prompt cache for every run, so the arms and the runs made before and after the cache was switched on compare.

- 126 runs, 202.86M tokens, $213.11 at list price (baseline $91.26, vision $121.85).
- The critic's own share of the vision runs: $3.29. The rest of the difference is the agent's extra turns after it is sent back.
- 101 runs used the prompt cache (same prompts, same model): $180.09 at list price, $35.09 billed. Billed for all 126 runs: $68.11.

Source: `experiments/results/vision/results.csv`.
