# Does a planner / coder / reviewer team beat a single coding agent?

**Short answer: not on these tasks.** Across six web-app benchmarks, a single Sonnet 4.6 agent
passes 93–100 % of the hidden tests; adding a planner and an independent reviewer moves that by at
most one or two tests in either direction, while costing 1.3–2× more and taking 2–3× longer.
Swapping in a weaker coder (Haiku 4.5) does not open a gap either. The reviewer almost never
rejects, and when we made it stricter it still missed the one real bug it was supposed to catch.

*Part of the EN.601.727 final project "Team Coding Agent" (JHU, Fall 2026). This page covers the
multi-agent-team feature (Jingyang Chen). Raw data: [`experiments/results/results.csv`](../experiments/results/results.csv);
every number below is reproducible with `python experiments/summarize.py`.*

---

## 1. What we compared

| arm | what runs |
|---|---|
| **single agent** (`baseline`) | the HW3 web-app agent as-is: one loop, all tools, up to 100 turns |
| **team** (`team`) | the same agent code, orchestrated as **planner → coder → reviewer**: the planner splits the spec into 3–5 tasks with acceptance criteria; for each task a coder implements it, then a *separate* reviewer (fresh context, read-only + test tools) returns `APPROVE` or `REJECT` with concrete issues; the coder gets up to 3 rounds |

Same model, same tools, same prompts for the parts that overlap. The team is a **harness change
only** — nothing is fine-tuned, and the reviewer never sees the hidden tests.

**Tasks.** Three HW3 apps (chat room, tetris, snake) plus six new ones we wrote for this project,
each with a precise spec, a few *visible* tests the agent can run, and a larger *hidden* suite
that is only run afterwards. Specs and hidden tests were validated against a reference
implementation before any agent ran. kanban and pixel_board were the *development* set (we
looked at their failures while building the team); the rest were run once the harness was
frozen. [`targets/README.md`](../targets/README.md) describes each task.

**Metrics.** Hidden-test pass rate (the headline), estimated cost at list prices, wall time,
tokens, number of reviewer rejections. 2–3 runs per setting; dots in the charts are individual runs.

## 2. Main result — Sonnet 4.6, single agent vs team

![hidden-test pass rate per task](results/pass_rate.png)

| task | hidden tests | single agent (passed per run) | team (passed per run) | cost / run | wall time / run |
|---|---|---|---|---|---|
| kanban | 15 | 15, 15, 15 | 15, 15, 15 | $1.5 → $2.7 | 1.5 → 4.9 min |
| pixel_board | 15 | 14, 14 | 15, 15 | $2.4 → $2.7 | 2.2 → 6.3 min |
| park_waits | 17 | 15, 16 | 15, 15 | $2.3 → $4.1 | 2.6 → 4.5 min |
| nba_standings | 19 | 15, 15 | not run (API daily quota) | $8.7 → — | 3.1 → — |
| room_booking | 43 | 42, 42 | 43, 43 | $4.1 → $5.0 | 4.0 → 7.1 min |
| order_flow | 27 | 27, 27 | 27, 27 | $1.9 → $3.2 | 1.8 → 4.5 min |

![cost per run](results/cost.png)

Reading the table: the team fixed the one missed test on pixel_board and the one on
room_booking, and lost one on park_waits. Everything else is a tie at or near 100 %.
**Across 11 Sonnet team runs the reviewer rejected exactly once.** It was a rubber stamp.

## 3. Why no gap? What the failures actually are

We read every failing hidden test of the single agent. They are not "hard" bugs:

| failure | task | what the agent did |
|---|---|---|
| exact text format | park_waits | spec: queue length shows `13`; agent rendered `13 in queue` — and the team made the *same* mistake |
| exact text format | park_waits | map marker should read `6`; agent rendered `6m` |
| number format | nba_standings | win % must be `.600`; agent printed `0.600`; averages must be `0.0`, agent printed `0` |
| counting rule | pixel_board | import should count only cells that changed (2); agent counted all 256 |
| validation | room_booking | missing field should be 400; agent returned 201 |
| timeout | nba_standings | players page hung for 30 s (selector/render issue) |

Two things follow. First, these tasks sit at the model's **ceiling**: a single pass reads the spec
well enough to get 93–100 %, so there is little left for a second agent to add. Second, the
remaining errors are *spec-reading* errors, exactly what a reviewer should catch — but our
reviewer verified by **reading the code and running the coder's own tests**, which share the
coder's misreading. Tests written by the author of the bug do not find the bug.

## 4. Does a weaker coder change the picture? (cost-matched arms)

The Harness² paper suggests harness gains show up most on weaker models. We re-ran the dev tasks
with Haiku 4.5 as the coder, in four cost-matched arms (plus the Sonnet numbers for reference):

![weaker model experiment](results/weaker_model.png)

| arm | kanban | pixel_board | cost / run | wall time / run |
|---|---|---|---|---|
| Sonnet solo | 15, 15, 15 | 14, 14 | $1.5 / $2.4 | 1.5 / 2.2 min |
| **Haiku solo** | 15, 15 | 14, 14 | $1.3 / $0.9 | 2.0 / 2.1 min |
| **Haiku team** (Haiku planner, coder, reviewer) | 15, 15 | 14, 14 | $4.1 / $3.6 | 15 / 7 min* |
| **Haiku coder + Sonnet planner & reviewer** | 15 (one run's evaluation failed) | 11, 14 | $4.1 / $4.7 | 10 / 10 min |

\* one Haiku-team run stalled 2 h on a dropped network connection; excluded from the time average.

- **Haiku alone already matches Sonnet** on these tasks, so there is still no headroom.
- A Haiku team costs 3–4× a Haiku solo run for the same score. Haiku loops much more in the
  multi-turn roles (5 M tokens in one kanban run).
- The mixed arm was the *worst*: a Sonnet reviewer rejected 4 times per run, and a Haiku coder
  re-working its code under review broke things that were right (11/15 once).
- Haiku is a poor reviewer on format grounds alone: **16 of its 21 reviews returned no parseable
  verdict** (the orchestrator then defaulted to APPROVE). Sonnet did this 5 times in 70 reviews, 4 of them by running out of turns mid-test.

## 5. A stricter reviewer (v2) — and why it still missed

After seeing the above we built reviewer v2 (`team.reviewer_version: 2`), still only a harness change:

- it must list the concrete spec rules it checked, each with `method`, `result` and `evidence`;
- it gets an `http.request` tool to probe the running server itself, plus `npm.install`;
- `APPROVE` with a failing check is downgraded to `REJECT`; running out of turns triggers one
  more no-tools call for a verdict; no verdict means `REJECT`, not `APPROVE`.

Run on `order_flow` (an order state machine we wrote specifically to have ~35 exact rules: error
precedence, idempotency keys, cents arithmetic):

| arm | hidden 27 | cost | time |
|---|---|---|---|
| single agent | 27, 27 | $1.9 | 1.8 min |
| team, reviewer v1 | 27, 27 | $3.2 | 4.5 min |
| team, reviewer v2 | **25, 25** | $4.7 | 5.7 min |

The single agent solved the "hard" task perfectly in two minutes. The v2 runs both shipped the
same bug (idempotent replay returned 409 instead of replaying the 200). The v2 reviewer did real
work — 12 HTTP probes, 11 checks, all the error-precedence rules verified by request — but for the
idempotency rule its recorded method was *"fs.read index.js idempotency logic"*: it **read the
code instead of sending the request**, judged it correct, and approved. The one rule it did not
probe was the one that was wrong. (Whether v2's coder was unluckier than v1's is noise at n = 2;
the point is that the reviewer had the tool to catch it and reasoned instead.)

## 6. What we conclude

1. **On from-scratch small web apps, a Sonnet-class model does not need a reviewer.** Single-agent
   pass rates of 93–100 % leave at most one or two tests to recover; the team recovers some, loses
   some, and costs 1.3–2× more. For a product decision this is a clear "don't, unless the task is
   harder than these".
2. **Review by reading is review by the same blind spot.** Both reviewer versions were most useful
   when they executed something (requests, tests) and least useful when they reasoned about code.
   A reviewer design should *require* execution evidence for behavioural rules and treat code
   reading as a hint only.
3. **Weaker models need the harness more but use it worse.** Haiku gained nothing from a team, cost
   3–4× more, and mostly failed to produce a verdict at all. Role prompts and output formats that
   work for a strong model are not free for a weak one.
4. **A negative result with a clean protocol is still a result.** Hidden tests, reference-validated
   specs, a dev/test split, cost-matched arms and 2–3 repeats are what let us say "no difference"
   rather than "we didn't see one".

### Threats to validity

- 2–3 runs per cell; a one-test difference is within run-to-run noise.
- Tasks are small (one Express server + one page, 2–7 minutes of agent time). Larger, multi-file
  or legacy-code tasks might behave differently; we did not test them.
- One task (nba_standings) has no team runs because the course API key's daily token quota ran out;
  one evaluation (kanban, mixed arm, run 1) failed on a Playwright download timeout.
- Costs are list-price estimates from token counts, not billed amounts.
- The reviewer v2 numbers come from one task and two runs each; we stopped there deliberately
  rather than keep tuning the reviewer against observed hidden failures.

## 7. What the agents built

Screenshots of the apps **as produced by the model** (course Bedrock key, Sonnet 4.6), run 1 of
each setting, seeded through each app's own API, no manual edits. Left: single agent. Right: team.
Same spec, same model — the team's output is not visibly better, just different.

| task | single agent | team |
|---|---|---|
| kanban | ![](results/apps/kanban__baseline.png) | ![](results/apps/kanban__team.png) |
| pixel_board | ![](results/apps/pixel_board__baseline.png) | ![](results/apps/pixel_board__team.png) |
| park_waits | ![](results/apps/park_waits__baseline.png) | ![](results/apps/park_waits__team.png) |
| nba_standings | ![](results/apps/nba_standings__baseline.png) | ![](results/apps/nba_standings__team.png) *(this team run was cut off by the API daily quota before the standings task; shown as-is)* |
| room_booking | ![](results/apps/room_booking__baseline.png) | ![](results/apps/room_booking__team.png) |
| order_flow | ![](results/apps/order_flow__baseline.png) | ![](results/apps/order_flow__team.png) |

The built apps themselves are in `experiments/runs/<task>__<setting>__r1/` on the machine that ran
the experiments (not committed: ~2 GB with `node_modules`); each run's full per-role logs are under
`.waa/logs/` there.

## 8. Reproduce

```bash
bash scripts/setup.sh && source .venv/bin/activate
export AWS_BEARER_TOKEN_BEDROCK=...          # course key, never committed
python experiments/run_experiments.py --targets kanban pixel_board park_waits room_booking order_flow \
       --settings baseline team --repeats 2
python experiments/summarize.py             # tables from experiments/results/results.csv
```

Settings available: `baseline`, `team`, `team_v2`, `baseline_haiku`, `team_haiku`, `team_mixed`,
`team_haiku_v2`, `team_mixed_v2`, `vision`, `memory`, `all`. Each run is a fresh copy of the
target in `experiments/runs/<target>__<setting>__r<n>/` with full per-role logs under `.waa/logs/`.
