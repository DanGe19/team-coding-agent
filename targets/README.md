# Benchmark tasks

Each folder is one task the agent must build from scratch. A task folder contains:

- `.waa/instruction.md` — the spec the agent reads (what to build, exact API, UI ids/classes)
- `.waa/config.json` — model, turn limit, protected files, feature flags
- `tests/` — **visible** tests (the agent can read and run them)

The apps WAA actually built for the HW3 tasks (chat_room, tetris M3, snake) are kept in
`experiments/reference/hw3_built/` — they are the base for the planted-bug benchmark.

**Hidden** tests for the new tasks live in `experiments/hidden_tests/<task>/` and are run by
`experiments/run_experiments.py` after the agent finishes. A known-good **reference solution**
for each new task is in `experiments/reference/<task>/` (never shown to the agent); every visible
and hidden API test passes against it.

| task | origin | what it stresses | visible | hidden |
|---|---|---|---|---|
| chat_room | HW3 | basic Express + Handlebars app, REST + UI | api + ui | — |
| tetris | HW3 (3 milestones) | game logic behind a fixed `window.__tetris` interface | ui per milestone | — |
| snake | HW3 custom task | "Portal Snake": wrap-around arena, seeded PRNG, leaderboard API | api + ui | — |
| kanban | new | CRUD with ordering invariants (renumbering, clamping) | 5 api + 3 ui | 8 api + 7 ui |
| park_waits | new | tick-based simulation, seeded randomness, map layout | 5 api + 3 ui | 10 api + 7 ui |
| nba_standings | new | derived statistics, tie-break rules, deletions roll back | 5 api + 3 ui | 12 api + 7 ui |
| pixel_board | new | undo/redo history, flood fill, pixel geometry | 5 api + 3 ui | 8 api + 7 ui |
| room_booking | new | **ten interacting rules** (grid, overlap, capacity, user double-booking, quota, blackouts, updates, cancel, recurring series, error precedence) | 5 api + 3 ui | 36 api + 7 ui |
| shop_ops_xl | new | **XL scale**: shop_ops + 8 more modules (simulated clock, bundles, loyalty tiers, backorders with auto-fill on receipt, invoices & payments gating shipment, shipments with tracking events, price history & scheduled changes, role notifications); ~130 rules, 8-view UI | 9 api + 3 ui | 45 api + 9 ui |
| shop_ops | new | **scale**: 8 interdependent modules (products, suppliers/POs with moving-average cost, two-warehouse inventory with reservations/transfers, customers/coupons, order state machine with atomic allocation, returns, reports, audit log) + a 5-view UI; ~60 rules | 8 api + 3 ui | 31 api + 6 ui |
| order_flow | new | **order state machine**: 9 states, 9 actions, who-may rules, preconditions, 5-level error precedence, idempotency keys, cents arithmetic with half-up rounding, exact UI formats | 8 api + 3 ui | 21 api + 6 ui |

## kanban — three-column board

A small Trello: fixed columns `todo / doing / done`, cards with `position` inside a column.
Add, move left/right (to the end of the target column), move up/down, edit, delete.
The trap is keeping `position` values gap-free after every move/delete and clamping
out-of-range positions. UI uses buttons (no drag and drop) so tests are deterministic.

## park_waits — theme-park wait times

Modelled on a real park: 5 lands, 11 rides with capacity, cycle duration and map coordinates.
Time advances in one-minute ticks; guests arrive, pick a ride (random or shortest wait), queue,
ride, and either pick again or leave. Wait = remaining cycle + ⌈queue / capacity⌉ × duration.
Everything is seeded (`POST /api/reset {seed}`) and the clock can be driven manually, so the
hidden tests contain a hand-verified 30-guest scenario with exact queue lengths at ticks 1, 2
and 5. Two views: a **board** grouped by land (green/yellow/red by wait) and a **map** with one
marker per ride at `(x%, y%)` — the map is the part meant for the vision feature (overlap,
wrong colours, markers outside the area are invisible to tests).

## nba_standings — league standings tracker

30 fixed real teams in two conferences; users record game results, players, per-game stat
lines and injuries. The app derives everything: W-L, pct, games behind, home/away, last 10,
streak, playoff / play-in / out zones, player averages. Sorting is pct → point diff → id.
A deterministic sample season (140 games, 90 fictional players, 822 stat lines, 3 injuries)
is shipped in `data/sample_season.json` and can be imported with one click; the hidden tests
assert the full East table, GB values and zones for it. Expected values were computed by an
independent Python implementation (`experiments/tools/gen_nba_sample.py`) and match the JS
reference.

## pixel_board — pixel editor with undo/redo

16×16 grid, 8-colour palette plus eraser, tools paint / flood fill / row / column / clear,
import/export JSON, named saves. All state and history live on the server. Rules that are easy
to get wrong: no-op operations are not recorded; a new operation after undo clears redo; the
undo stack is capped at 50; loading a save or importing is itself an undoable step; flood fill
is 4-neighbour only. The UI test also checks that cells are equal squares with no gaps.

## room_booking — meeting rooms with many interacting rules

Four rooms, 08:00–20:00, 15-minute grid. Ten rules (R1–R10) apply to every create/update:
half-open overlap, capacity, a user cannot double-book across rooms, max 3 per user per day,
admin blackouts, updates exclude the booking itself, cancel keeps the record, all-or-nothing
weekly series with per-date conflict report, and a fixed error precedence. Designed so that a
single pass "make the visible tests green" leaves many rules unimplemented; 36 hidden API tests
cover each rule and their combinations. Writing the hidden tests exposed two mistakes in the
tests themselves (caught by the reference), which is the intended level of rule density.

## order_flow — order state machine with exact error semantics

Five fixed users (customers, managers, warehouse). Orders move draft → submitted → approved →
paid → shipped → delivered, with reject/reopen, cancel and refund branches. Every transition has a
who-may rule and some have preconditions; errors must be reported in a fixed order (404 → 400 →
409 ILLEGAL_TRANSITION with the sorted `allowed` list → 403 FORBIDDEN → 422 PRECONDITION_FAILED
with a `reason`). `Idempotency-Key` replays the first successful response (snapshot, header
`Idempotent-Replayed`), mismatched actions are 409. Money is integer cents with a 10 % discount
threshold, 8 % tax, a shipping rule on the discounted subtotal and half-up rounding. The UI must
show only the buttons legal for the selected actor, format money with thousands separators and
render history newest-first with user names. Designed after we saw that the earlier tasks were
solved nearly perfectly by a single agent: the difficulty is rule precision, not code volume.
Reference passes all 38 tests three times in a row.

## shop_ops — a back-office system (the "scale" task)

Built after order_flow showed that rule *precision* alone does not separate a single agent from
a team: a single Sonnet pass handled ~35 exact rules in two minutes with budget to spare. shop_ops
raises *size* instead: eight modules that depend on each other (receiving a purchase order moves the
moving-average cost that the valuation report uses; confirming an order reserves stock that
transfers must respect; returns restock in reverse allocation order; every mutation lands in a
filterable audit log), a cross-cutting role check on every endpoint, and a five-view UI. The spec is
~160 dense lines / ~60 rules; the reference is ~430 lines of server code. The hypothesis under test is
that a single pass starts to miss or contradict things at this size, which is where a planner
(decomposition) and a reviewer (per-module checks) could matter. Reference passes all 48 tests
three times in a row.

## shop_ops_xl — the XL point on the size axis

Strictly a superset of shop_ops: its spec is shop_ops' text with eight modules appended and a few
rules widened (ship needs a paid invoice, money has a tier discount, lines can be bundles). The new
modules are chosen to cross-cut the old ones: receiving a purchase order auto-fills backorders,
which creates invoices and notifications; a shipment's `delivered` event upgrades the customer's
tier, which changes the discount on their *next* order; moving the clock applies scheduled prices,
which changes bundle prices computed on read. Spec ≈ 4,700 words (shop_ops 2,450), reference ≈ 725
server lines (shop_ops 440), 63 tests in all; reference passes them three times in a row.

## Bug-fix tasks (`targets/bugfix_*`)

Generated by `experiments/tools/make_bugfix_targets.py` from the reference apps: the full working
app with **one planted functional bug**, an instruction that describes only the user-visible
symptom, the app's visible tests (which still pass), and the app's full hidden suite as hidden
tests (one of which exposes the bug; the rest catch regressions). `--check` verifies that property.

| target | app | planted bug |
|---|---|---|
| bugfix_kanban_delete_gap | kanban | positions not renumbered after delete |
| bugfix_park_closed_queue | park_waits | closing a ride drops its queued guests instead of releasing them |
| bugfix_pixel_redo_stale | pixel_board | redo stack not cleared by a new operation |

These are the functional half of the proposal's planted-bug benchmark; the visual half is below.

## Visual-bug tasks (`targets/vbug_*`)

Built by the same generator (`--kind visual`) for the vision feature. Each is a full working app
with **one defect that only shows on the rendered page**: every visible test passes, so tests
alone do not find it. The differences from the `bugfix_*` tasks:

- **The instruction is blind.** Every task says only "Review this app against its specification,
  including how it looks, and fix anything wrong." There is no symptom to start from.
- **The folder name is neutral** (number + app). The agent sees its working-directory path in tool
  output, so a name that described the defect would give it away. The descriptive name is in the
  table below and in `visual/bug.json`.
- **Hidden tests = the app's hidden suite + an oracle.** The oracle is
  `experiments/hidden_tests/<target>/visual/ui.test.js`. It measures what is on screen (computed
  colours, element geometry, canvas pixels), never the text of the CSS, so any repair that makes
  the page right passes. A task is solved when no hidden test fails.

| target | app | what a person sees | group |
|---|---|---|---|
| vbug_01_park_waits | park_waits | all eleven map markers are piled up in the top-left corner of the map | anticipated |
| vbug_02_kanban | kanban | the card buttons are drawn on top of the card titles | anticipated |
| vbug_03_kanban | kanban | at 800 px the third column runs off the right edge (fine at 1280 px) | anticipated |
| vbug_04_nba_standings | nba_standings | at 800 px the West table runs off the right edge (fine at 1280 px) | anticipated |
| vbug_05_chat_room | chat_room (HW3 build) | message text is the same colour as the card, so no message can be read | anticipated |
| vbug_06_snake | snake (HW3 build) | the square board is drawn 480 x 360, so cells are flat and the apple is an oval | not anticipated |
| vbug_07_pixel_board | pixel_board | nothing shows which tool and which colour are selected | not anticipated |
| vbug_08_park_waits | park_waits | map markers: long waits are green and short waits are red, against the legend | not anticipated |
| vbug_09_room_booking | room_booking | booking blocks drift above their time rows, more so later in the day | not anticipated |
| vbug_10_tetris | tetris (HW3 build) | with `?test=1` the board stays blank after Start. **Not planted**: the HW3 agent built it this way | not anticipated |

"Not anticipated" means the defect was chosen by looking at the rendered page, without reading
the layout probe (`waa/vision_probe.py`), so these five test whether the vision loop finds things
nobody wrote a measurement for. `vbug_01` to `vbug_05` are the "anticipated" group: overlap,
sideways overflow at a narrow width and unreadable text, which the probe measures. For
`vbug_01` one test of park_waits' own hidden suite also fails before the fix (it is listed in
`visual/bug.json`). The three HW3 builds have no app hidden suite, so their only hidden tests
are the oracle. Which screen shows each defect is the `view` field of
`visual/bug.json`, a key of `experiments/vision_views.json`; each target's `.waa/config.json`
names its app under `vision.app`.

```bash
python experiments/tools/make_bugfix_targets.py --kind visual            # rebuild the targets
python experiments/tools/make_bugfix_targets.py --kind visual --check    # prove every oracle
```

`--check` runs each task in a browser and proves four things: on the task as shipped the visible
tests pass and the oracle fails; with the defect removed everything passes; with each *other*
reasonable repair listed under `accept` the oracle also passes; and with each non-fix under
`reject` (for example, recolouring the legend to match the wrong markers) it still fails. The
first run installs the test dependencies and Playwright's Chromium into
`experiments/runs/_check_deps`; set `VBUG_NODE_MODULES` to reuse an existing `node_modules`.

To add one: write the oracle first at `experiments/hidden_tests/<id>/visual/ui.test.js` (read the
base URL from `process.env.VBUG_BASE_URL || 'http://localhost:3000'`), add an entry to
`VISUAL_BUGS` in the generator, then run `--only <id> --check`.

## Writing a new task

1. Copy a task folder; write `instruction.md` with exact ids/classes and a full API spec.
2. Write the reference solution first (`experiments/reference/<task>/`), then visible and hidden
   tests against it. If a number in a test comes from a computation, derive it a second way
   (by hand or in Python) before trusting it.
3. Keep visible tests to the basics; put the spec's corners in the hidden set.
4. Add a row to the table above and to `TEAM_NOTES.md`.
