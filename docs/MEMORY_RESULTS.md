# Does long-term memory make the agent better on later tasks?

**Short answer: slightly cheaper, not more correct, and the effect is within run-to-run noise.**
Over five tasks in a fixed order, the single Sonnet 4.6 agent with memory on cost 7.5 % less and used
7.8 % fewer tokens than the same agent with memory off. The two settings passed the same share of
hidden tests (188 vs 187 of 191). But on the first task, where memory has no lessons yet and the
prompt is identical, the memory-on runs were also 13 % cheaper. Differences of that size are noise.
The memory works as built: it learns concrete, reusable lessons and the agent receives them. It just
has little room to help an agent that already passes 98 % of the hidden tests.

*Part of the EN.601.727 final project "Team Coding Agent" (JHU, Fall 2026). This page covers the
long-term-memory feature (Kaicheng Cao). Raw data: [`experiments/results/memory_curve.csv`](../experiments/results/memory_curve.csv)
(rows with `status=done`). The lesson stores are in [`experiments/results/memory_stores/`](../experiments/results/memory_stores/).
The charts and tables come from `python experiments/plot_memory.py`.*

---

## 1. What memory does

```
before a run   instruction ──keyword match──▶ store (JSON, outside the working dir) ──top 5──▶ system prompt
after a run    events.jsonl ──digest──▶ 1 LLM call ──▶ ≤ 5 new lessons ──dedupe──▶ store
```

- **Retrieval** uses keyword overlap and makes no LLM call. Up to `top_k` (5) lessons go into the
  system prompt under "Lessons from previous runs". With `--team`, the planner and the coder receive
  them; the reviewer does not.
- **Learning** happens after the run. A digest of the run's events (failed tool calls, test results,
  reviewer rejections, the steps that made the context grow the most) goes to one LLM call, which
  returns at most 5 lessons of at most 300 characters each. A lesson that nearly duplicates a stored
  one raises that lesson's `seen` count instead of being added.
- **Cost:** the lesson-writing call is about 1,300 tokens, roughly $0.005 per run. The costs below
  include it.
- Memory is off by default. Turn it on with `"memory": {"enabled": true}` in `.waa/config.json`.
  Code: `waa/memory.py`.

## 2. Experiment

**Learning curve.** The same five tasks run in a fixed order:
`kanban → pixel_board → park_waits → order_flow → room_booking`.

- **memory on:** the store starts **empty** for each repeat and grows from task to task. Task *n*
  sees the lessons learned on tasks 1…*n*−1.
- **memory off:** the plain single agent (the `baseline` of [RESULTS.md](RESULTS.md)) runs the same
  tasks.

Two repeats of each setting, with Sonnet 4.6 and hidden tests scored afterwards. The first task is a
built-in control: memory on has no lessons yet, so its prompt is the same as with memory off.

**Missing runs.** 18 of the 20 planned runs finished. Both repeat-2 runs of `room_booking`
(memory off and memory on) were cut off by the API's daily token quota, and the course API key
expired before they could be re-run. Repeat 2 therefore has 4 paired tasks instead of 5.

## 3. Results

![cost per run, memory off vs on](results/memory_cost.png)

| step | task | lessons given | off, r1 | off, r2 | on, r1 | on, r2 |
|---|---|---|---|---|---|---|
| 1 | kanban | 0 | 15/15 · $1.34 | 12/15 · $1.39 | 15/15 · $1.16 | 15/15 · $1.22 |
| 2 | pixel_board | 2 | 15/15 · $2.32 | 15/15 · $2.37 | 15/15 · $2.41 | 15/15 · $2.35 |
| 3 | park_waits | 4 | 17/17 · $1.99 | 17/17 · $2.19 | 17/17 · $2.10 | 17/17 · $2.11 |
| 4 | order_flow | 5 | 26/27 · $2.24 | 27/27 · $2.02 | 27/27 · $1.93 | 25/27 · $1.92 |
| 5 | room_booking | 5 | 43/43 · $3.10 | — | 42/43 · $2.36 | — |

*Cells give hidden tests passed and the estimated cost of the run at list prices. "Lessons given" is
the number of lessons in the prompt, capped at `top_k` = 5. By the last step the store held 7–8 lessons.*

Same task, same repeat, memory off vs memory on:

| repeat | pairs | hidden passed, off | hidden passed, on | cost off | cost on | cost change | token change |
|---|---|---|---|---|---|---|---|
| 1 | 5 | 116/117 | 116/117 | $11.00 | $9.95 | −9.5 % | −9.7 % |
| 2 | 4 | 71/74 | 72/74 | $7.97 | $7.59 | −4.7 % | −5.2 % |
| **all** | **9** | **187/191** | **188/191** | **$18.96** | **$17.54** | **−7.5 %** | **−7.8 %** |

![learning curve](results/memory_curve.png)

**How to read it.**

1. **Correctness does not change.** With memory off the agent already passes 98 % of the hidden tests.
   The few failures go both ways: memory off loses 3 kanban tests in repeat 2, and memory on loses
   2 order_flow tests in repeat 2. This matches the ceiling effect reported in [RESULTS.md](RESULTS.md).
2. **Cost goes down a little, but the control says that is noise.** Over the 7 pairs where lessons
   were given (steps 2–5), memory on is 6.6 % cheaper. On step 1, where no lessons were given and the
   prompt was identical, it is 13 % cheaper. Single runs of the same task vary by ±10–15 %, so two
   repeats cannot separate a 5–10 % effect from noise.
3. **The curve is not monotone.** On pixel_board and park_waits (2 and 4 lessons) memory on costs
   about the same as memory off (−4 % to +5 % per pair). The large savings are on order_flow (about
   −10 % against the memory-off mean in both repeats) and room_booking (−24 %, one run). Those are the two later, more rule-heavy tasks, where the
   lesson "read every test file first, then write the whole server in one pass" plausibly saves
   rewrites. It is consistent with the hypothesis, but rests on one or two runs per point.

## 4. What it learned

The two repeats started from empty stores and learned almost the same lessons on their own. These are
the repeat-2 lessons (`memory_stores/r2.json`), lightly shortened:

| learned on | lesson | kind |
|---|---|---|
| kanban | Read both test files before writing code; the UI test's CSS classes and data attributes must be in the HTML from the start. | general process ✔ |
| kanban | Renumber positions (close gaps) in one shared helper called after every move or delete. | task-specific, correct ✔ |
| pixel_board | For "server-side state, thin client", read the tests to list every endpoint and response field before writing `index.js`. | general process ✔ |
| pixel_board | Flood fill: use an iterative BFS queue, and treat "start cell already has the target value" as a no-op. | algorithmic, correct ✔ |
| park_waits | "All tests passed on the first run; keep the order: read tests, write all files, run tests." | **restates an existing lesson** ✘ |
| park_waits | Tick-based simulation: one function with clearly separated phases, matching a single `POST /api/tick`. | task-specific ✔ |
| order_flow | State machines: put the guards (role, state, validation, money) in one ordered pipeline so error precedence matches. | general, transferable ✔ |
| order_flow | Money in cents: compute every derived total in one shared `recalculate()` helper. | general, transferable ✔ |

Repeat 1 learned the same kanban, pixel_board and "tests first" lessons, which means they are stable
rather than lucky. It also shows the two weaknesses of the lesson writer:

- **Self-confirming lessons.** After a clean run it writes "the strategy is confirmed optimal, keep
  it". That adds no new information and takes a `top_k` slot.
- **Garbled lessons.** One room_booking lesson ("split the file write … but write the complete
  content in one call") contradicts itself.

A stricter prompt ("only write a lesson if something went wrong or was slow"), or a filter that drops
lessons with no concrete technical content, would fix both.

## 5. Limitations

- **Sample size.** 18 runs, 1–2 per cell, with no confidence intervals. All effects above are
  directional, not significant.
- **Ceiling.** The tasks are ones the agent already solves. Memory should matter more on tasks where
  the agent repeatedly makes the same mistake, such as shop_ops_xl or the bug-fix targets, or with a
  weaker coder (Haiku). We did not get to run those.
- **One task order.** The lessons learned depend on the order. A transfer experiment, where a frozen
  store is built from chat_room and snake and then evaluated on new tasks (supported by
  `run_experiments.py --settings memory`), was planned but not run.
- **Cost of the experiment.** $48 in total, including about $11.5 spent on runs that were cut off by
  the daily quota.

## 6. Reproduce

```bash
python experiments/run_memory_curve.py --sequence kanban pixel_board park_waits order_flow room_booking \
    --settings baseline memory --repeats 2          # resumes where it stopped; --dry-run checks without the API
pip install matplotlib && python experiments/plot_memory.py
```
