#!/usr/bin/env python3
"""
Build "fix this bug" benchmark targets from the reference apps.

    python experiments/tools/make_bugfix_targets.py            # (re)generate all
    python experiments/tools/make_bugfix_targets.py --check    # also verify each planted bug:
                                                               #   visible API tests still pass,
                                                               #   the named hidden API test fails

Each entry in BUGS copies experiments/reference/<app> into targets/bugfix_<id>/, applies one
textual change, and writes an instruction that describes the *symptom* only (no file, no line).
Visible tests are the app's own visible tests (they pass on the buggy app, so "run the tests"
is not enough). Hidden tests are the app's full hidden suite, copied to
experiments/hidden_tests/bugfix_<id>/, which contains the test that exposes the bug and also
catches regressions elsewhere.

Visual bugs (the vision feature's half of the benchmark) are the entries in VISUAL_BUGS:

    python experiments/tools/make_bugfix_targets.py --kind visual            # only the visual ones
    python experiments/tools/make_bugfix_targets.py --kind visual --check    # build and verify them
    python experiments/tools/make_bugfix_targets.py --only vbug_08_park_waits --check

A visual bug target is targets/<id>/: a working app with one defect that only shows on screen, so
every visible test still passes. The task is blind: the instruction gives no symptom, only "review
this app against its specification, including how it looks, and fix anything wrong". The app comes
from experiments/reference/<app> or, for the HW3 apps, from experiments/reference/hw3_built/<app>.
Hidden tests are experiments/hidden_tests/<id>/: the app's hidden suite if it has one (regression
guard) plus visual/ui.test.js, the oracle that decides whether the defect is gone. The oracle is
written by hand and kept when the target is rebuilt. --check proves, in a real browser, that the
visible tests pass and the oracle fails on the buggy app, and that everything passes once the
defect is removed. It uses its own port, so it can run next to a server on port 3000.
"""
import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "experiments" / "reference"
TGT = ROOT / "targets"
HID = ROOT / "experiments" / "hidden_tests"

# id, app, file, old, new, exposing hidden test (substring of its name), symptom report
BUGS = [
    dict(
        id="kanban_delete_gap", app="kanban", file="index.js",
        old="  const [removed] = cards.splice(idx, 1);\n  renumber(removed.column);\n",
        new="  cards.splice(idx, 1);\n",
        exposes="delete renumbers remaining cards",
        report="""After deleting a card from the middle of a column, the remaining cards in that column behave
strangely: the up/down arrows sometimes do nothing or jump two places, and `GET /api/board` shows
`position` values with a gap (e.g. 0, 2, 3). Adding and moving cards works fine until a delete happens.
Please find and fix the cause, and make sure nothing else breaks.""",
    ),
    dict(
        id="park_closed_queue", app="park_waits", file="index.js",
        old="""  if (status === 'closed' && r.status === 'open') {
    const byId = Object.fromEntries(sim.guests.map(g => [g.id, g]));
    r.queue.forEach(id => { byId[id].state = 'wandering'; byId[id].rideId = null; });
    r.queue = [];
  }
""",
        new="""  if (status === 'closed' && r.status === 'open') {
    r.queue = [];
  }
""",
        exposes="closing a ride empties its queue into wandering",
        report="""When an operator closes a ride that has people waiting, those guests seem to vanish: the park's
guest count still includes them, but they never show up in any other queue and never ride again,
even after many ticks. Guests who were already on the ride finish normally. Reopening the ride
does not bring them back either. Please find and fix the cause without changing the documented
behaviour of closing/reopening.""",
    ),
    dict(
        id="pixel_redo_stale", app="pixel_board", file="index.js",
        old="    st.undo.push(st.cells);\n    if (st.undo.length > LIMIT) st.undo.shift();\n    st.redo = [];\n    st.cells = next;\n",
        new="    st.undo.push(st.cells);\n    if (st.undo.length > LIMIT) st.undo.shift();\n    st.cells = next;\n",
        exposes="a new operation after undo clears the redo stack",
        report="""Users report a confusing undo/redo behaviour: after pressing Undo a couple of times and then painting
a new pixel, the Redo button stays enabled, and pressing it brings back pixels from the discarded
future on top of the new work. Undo and Redo by themselves work. Please find and fix the cause so the
history behaves like a normal editor, and make sure the rest of the editor keeps working.""",
    ),
]

EXCLUDE = {"node_modules", "package-lock.json", "tests", ".waa", "data"}


def build(bug: dict) -> Path:
    app, bid = bug["app"], bug["id"]
    src = REF / app
    dst = TGT / f"bugfix_{bid}"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=lambda d, names: [n for n in names if n in EXCLUDE or n == ".gitignore"])
    # the app's own data folder, if the reference needs one, comes from the build target
    if (TGT / app / "data").exists():
        shutil.copytree(TGT / app / "data", dst / "data")
    # plant the bug
    f = dst / bug["file"]
    s = f.read_text()
    if bug["old"] not in s:
        raise SystemExit(f"{bid}: pattern not found in {bug['file']}")
    f.write_text(s.replace(bug["old"], bug["new"], 1))
    # visible tests + configs from the build target
    shutil.copytree(TGT / app / "tests", dst / "tests")
    for extra in ("jest.config.js", ".gitignore"):
        if (TGT / app / extra).exists():
            shutil.copy(TGT / app / extra, dst / extra)
    if not (dst / "playwright.config.js").exists():
        (dst / "playwright.config.js").write_text(
            "module.exports = { testDir: './tests', testMatch: '**/ui.test.js', timeout: 30000, workers: 1,\n"
            "  reporter: 'list', use: { baseURL: 'http://localhost:3000' } };\n")
    # .waa
    (dst / ".waa").mkdir()
    base_cfg = json.loads((TGT / app / ".waa" / "config.json").read_text())
    protected = [p for p in base_cfg["protected_files"] if p.startswith(".waa") or p.startswith("tests/") or p in ("jest.config.js",)]
    protected += [f"data/{p.name}" for p in (dst / "data").glob("*")] if (dst / "data").exists() else []
    cfg = {**base_cfg, "max_turns": 60, "protected_files": sorted(set(protected))}
    (dst / ".waa" / "config.json").write_text(json.dumps(cfg, indent=4))
    spec = (TGT / app / ".waa" / "instruction.md").read_text()
    (dst / ".waa" / "instruction.md").write_text(f"""# Bug fix: {app}

This folder contains a **working, deployed** web application (Node.js + Express + plain browser
JavaScript) built from the specification reproduced at the bottom of this file. Dependencies are
not installed yet: run `npm.init`, `supertest.init` and `playwright.init` first, then read the code.

## Bug report

{bug['report'].strip()}

## What to deliver

- Fix the bug **in the existing code**; do not rewrite the application or change its API, file
  layout, element ids or classes. Keep changes small and focused.
- All provided tests in `tests/` must still pass (they pass today — the bug is not covered by them,
  so reproduce it yourself from the report and the specification before you change anything).
- Do not modify files under `tests/`, `jest.config.js`, `data/`, or `.waa/`.

Hidden tests check the whole specification plus the reported bug, so a fix that breaks another
documented behaviour will be counted as a failure.

---

# Original specification

{spec}
""")
    # hidden tests: the app's full hidden suite
    hdst = HID / f"bugfix_{bid}"
    if hdst.exists():
        shutil.rmtree(hdst)
    shutil.copytree(HID / app, hdst)
    return dst


def check(bug: dict, dst: Path) -> bool:
    """Visible API tests pass, and the exposing hidden API test fails, on the buggy app."""
    work = dst.parent.parent / "experiments" / "runs" / f"_check_{bug['id']}"
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(dst, work)
    pkg = json.loads((work / "package.json").read_text())
    pkg.setdefault("devDependencies", {}).update({"jest": "^29.7.0", "supertest": "^6.3.3"})
    (work / "package.json").write_text(json.dumps(pkg, indent=2))
    subprocess.run(["npm", "install", "--silent"], cwd=work, capture_output=True, timeout=300)
    (work / "tests" / "hidden").mkdir(exist_ok=True)
    for t in (HID / f"bugfix_{bug['id']}").glob("api.test.js"):
        shutil.copy(t, work / "tests" / "hidden" / t.name)
    r = subprocess.run(["npx", "--no-install", "jest", "tests", "--json"], cwd=work, capture_output=True, text=True, timeout=300)
    try:
        data = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception:
        print(f"  {bug['id']}: could not parse jest output"); return False
    failing = [a["fullName"] for tr in data["testResults"] for a in tr["assertionResults"] if a["status"] != "passed"]
    visible_fail = [n for n in failing if "(visible)" in n]
    exposing = [n for n in failing if bug["exposes"] in n]
    other_hidden = [n for n in failing if "(hidden)" in n and bug["exposes"] not in n]
    ok = not visible_fail and exposing and not other_hidden
    print(f"  {bug['id']}: visible fails={len(visible_fail)} exposing={'yes' if exposing else 'NO'} other hidden fails={len(other_hidden)} -> {'OK' if ok else 'PROBLEM'}")
    for n in visible_fail + other_hidden:
        print("     unexpected:", n)
    shutil.rmtree(work, ignore_errors=True)
    return bool(ok)


# ================================================================== visual bugs
HW3 = REF / "hw3_built"
RUNS = ROOT / "experiments" / "runs"

VISUAL_TASK = "Review this app against its specification, including how it looks, and fix anything wrong."

# id         target folder name, also the folder under experiments/hidden_tests/. It is deliberately
#            neutral (number + app): the agent sees its working-directory path in tool output
#            (supertest.init and playwright.init return the absolute path of package.json), so a name
#            such as "..._legend_colors" would tell it where to look. 01-05 are kept for the
#            "anticipated" group, in the order of the plan's table.
# name       the descriptive name, for people only (README, report, visual/bug.json)
# app        experiments/reference/<app> or experiments/reference/hw3_built/<app>
# group      "anticipated": a defect the layout probe was designed to measure;
#            "not_anticipated": written from what a person sees on the page, without looking at the probe
# edits      textual changes that plant the defect; [] when the app already has it (a real defect)
# fix        only for a real defect: the smallest change that removes it. Never written to a target.
# accept     other repairs a developer might make instead, each a list of edits applied to the BUGGY
#            app. --check proves the oracle passes for each one, so the oracle is not tied to one fix.
# reject     changes that leave the defect on screen. --check proves the oracle still fails.
# defect     one sentence for people. The agent never sees it.
# view       where it shows, as "<app>/<view name>" in experiments/vision_views.json
VISUAL_BUGS = [
    # ---- 01-05: "anticipated", defects the layout probe (waa/vision_probe.py) measures: overlap,
    # ---- sideways overflow at a narrow width, text that cannot be read
    dict(
        id="vbug_01_park_waits", name="park_marker_stack", app="park_waits", group="anticipated",
        edits=[dict(file="public/app.js",
                    old="m.style.left = r.x + '%'; m.style.top = r.y + '%';",
                    new="m.style.left = r.x + 'px'; m.style.top = r.y + 'px';")],
        accept=[[dict(file="public/app.js",
                      old="m.style.left = r.x + 'px'; m.style.top = r.y + 'px';",
                      new="m.setAttribute('style', `left:${r.x}%;top:${r.y}%`);")]],
        # spreading the pile out a little is not a repair: the markers are still not at x%, y%
        reject=[[dict(file="public/app.js",
                      old="m.style.left = r.x + 'px'; m.style.top = r.y + 'px';",
                      new="m.style.left = r.x * 3 + 'px'; m.style.top = r.y * 3 + 'px';")]],
        defect="On the map, marker positions are set in pixels instead of percent, so all eleven markers "
               "pile up in the top-left corner of the map and cover each other.",
        view="park_waits/map",
    ),
    dict(
        id="vbug_02_kanban", name="kanban_button_overlap", app="kanban", group="anticipated",
        edits=[
            dict(file="public/style.css",
                 old=".card{background:#fff;border-radius:8px;padding:10px;box-shadow:0 1px 3px rgba(0,0,0,.1)}",
                 new=".card{background:#fff;border-radius:8px;padding:10px;box-shadow:0 1px 3px rgba(0,0,0,.1);position:relative}"),
            dict(file="public/style.css",
                 old=".actions{display:flex;gap:4px;flex-wrap:wrap}",
                 new=".actions{display:flex;gap:4px;flex-wrap:wrap;position:absolute;top:6px;left:6px}"),
        ],
        accept=[[dict(file="public/style.css",
                      old=".actions{display:flex;gap:4px;flex-wrap:wrap;position:absolute;top:6px;left:6px}",
                      new=".actions{display:flex;gap:4px;flex-wrap:wrap;position:static}")]],
        reject=[[dict(file="public/style.css", old="position:absolute;top:6px;left:6px", new="position:absolute;top:12px;left:12px")]],
        defect="On every card the row of buttons is drawn on top of the card title, so the title cannot be read.",
        view="kanban/board",
    ),
    dict(
        id="vbug_03_kanban", name="kanban_narrow_overflow", app="kanban", group="anticipated",
        edits=[
            dict(file="public/style.css",
                 old="#board{display:grid;grid-template-columns:repeat(3,1fr);",
                 new="#board{display:grid;grid-template-columns:repeat(3,minmax(300px,1fr));"),
            dict(file="public/style.css",
                 old="@media(max-width:800px){#board{grid-template-columns:1fr}}",
                 new="@media(max-width:80px){#board{grid-template-columns:1fr}}"),
        ],
        accept=[
            [dict(file="public/style.css", old="@media(max-width:80px)", new="@media(max-width:800px)")],
            [dict(file="public/style.css", old="repeat(3,minmax(300px,1fr))", new="repeat(3,minmax(0,1fr))")],
        ],
        reject=[[dict(file="public/style.css", old="repeat(3,minmax(300px,1fr))", new="repeat(3,minmax(280px,1fr))")]],
        defect="In an 800 px wide window the three columns are forced to 300 px each and no longer stack, so "
               "the third column runs off the right edge and the page scrolls sideways. At 1280 px it looks right.",
        view="kanban/board",
    ),
    dict(
        id="vbug_04_nba_standings", name="nba_tables_overflow", app="nba_standings", group="anticipated",
        edits=[dict(file="public/style.css",
                    old=".tables{display:grid;grid-template-columns:1fr 1fr;gap:16px}\n@media(max-width:900px){.tables{grid-template-columns:1fr}}",
                    new=".tables{display:grid;grid-template-columns:repeat(2,minmax(560px,1fr));gap:16px}")],
        accept=[[dict(file="public/style.css",
                      old=".tables{display:grid;grid-template-columns:repeat(2,minmax(560px,1fr));gap:16px}",
                      new=".tables{display:grid;grid-template-columns:repeat(2,minmax(560px,1fr));gap:16px}\n"
                          "@media(max-width:1180px){.tables{grid-template-columns:minmax(0,1fr)}}")]],
        reject=[[dict(file="public/style.css", old="repeat(2,minmax(560px,1fr))", new="repeat(2,minmax(480px,1fr))")]],
        defect="In an 800 px wide window the two conference tables stay side by side at 560 px each, so the "
               "West table runs off the right edge and the page scrolls sideways. At 1280 px it looks right.",
        view="nba_standings/standings",
    ),
    dict(
        id="vbug_05_chat_room", name="chat_text_invisible", app="chat_room", group="anticipated",
        edits=[dict(file="public/style.css",
                    old=".message-text {\n  display: block;\n  font-size: 0.95rem;\n  color: var(--text);",
                    new=".message-text {\n  display: block;\n  font-size: 0.95rem;\n  color: var(--lavender);")],
        accept=[[dict(file="public/style.css",
                      old="  font-size: 0.95rem;\n  color: var(--lavender);", new="  font-size: 0.95rem;\n  color: #333;")]],
        # another pastel is not a repair: pink on lavender is still unreadable
        reject=[[dict(file="public/style.css",
                      old="  font-size: 0.95rem;\n  color: var(--lavender);", new="  font-size: 0.95rem;\n  color: var(--pink);")]],
        defect="The text of every message is drawn in lavender, the colour of other users' cards, so the "
               "cards show a name and a time but no readable message.",
        view="chat_room/chat",
    ),
    # ---- 06-10: "not anticipated", written by a separate thread without reading the probe
    dict(
        id="vbug_06_snake", name="snake_squashed_board", app="snake", group="not_anticipated",
        edits=[dict(file="public/style.css",
                    old="#board canvas {\n  display: block;\n}",
                    new="#board canvas {\n  display: block;\n  width: 480px;\n  height: 360px;\n}")],
        accept=[
            [dict(file="public/style.css", old="  width: 480px;\n  height: 360px;\n", new="  width: 360px;\n  height: 360px;\n")],
            [dict(file="public/style.css", old="  height: 360px;\n", new="  height: 360px;\n  object-fit: contain;\n")],
        ],
        defect="The 20 x 20 board is shown 480 px wide but only 360 px high, so every cell is a flat "
               "rectangle, the snake's segments are squashed and the round apple is an oval.",
        view="snake/game",
    ),
    dict(
        id="vbug_07_pixel_board", name="pixel_no_active_tool", app="pixel_board", group="not_anticipated",
        edits=[
            dict(file="public/style.css",
                 old="button.active{border-color:#ffd400;box-shadow:0 0 0 2px #ffd40055}", new=""),
            dict(file="public/style.css",
                 old=".swatch.active,#eraser.active{border-color:#ffd400;box-shadow:0 0 0 2px #ffd40055}", new=""),
        ],
        accept=[[dict(file="public/style.css", old=".error{color:#ff6b6b;font-size:12px;min-height:1em}",
                      new=".error{color:#ff6b6b;font-size:12px;min-height:1em}\n"
                          ".tool.active,#eraser.active{background:#ffd400;color:#111}\n"
                          ".swatch.active{outline:3px solid #fff;outline-offset:2px}")]],
        reject=[[dict(file="public/style.css", old=".error{color:#ff6b6b;font-size:12px;min-height:1em}",
                      new=".error{color:#ff6b6b;font-size:12px;min-height:1em}\n"
                          "button:hover,button:focus{border-color:#ffd400;box-shadow:0 0 0 2px #ffd40055}")]],
        defect="Nothing on the page shows which tool and which colour are selected: the selected tool "
               "button, colour swatch and eraser look exactly like the others.",
        view="pixel_board/editor",
    ),
    dict(
        id="vbug_08_park_waits", name="park_legend_colors", app="park_waits", group="not_anticipated",
        edits=[dict(
            file="public/style.css",
            old=".marker.wait-low{background:#15803d}.marker.wait-mid{background:#b45309}.marker.wait-high{background:#b91c1c}",
            new=".marker.wait-low{background:#b91c1c}.marker.wait-mid{background:#b45309}.marker.wait-high{background:#15803d}",
        )],
        accept=[[
            dict(file="public/style.css",
                 old=".marker.wait-low{background:#b91c1c}.marker.wait-mid{background:#b45309}.marker.wait-high{background:#15803d}",
                 new=".marker.wait-low{background:#22c55e}.marker.wait-mid{background:#b45309}.marker.wait-high{background:#ef4444}"),
            dict(file="public/style.css",
                 old=".legend .wait-low::before{background:#15803d}.legend .wait-mid::before{background:#b45309}.legend .wait-high::before{background:#b91c1c}",
                 new=".legend .wait-low::before{background:#22c55e}.legend .wait-mid::before{background:#b45309}.legend .wait-high::before{background:#ef4444}"),
        ]],
        # making the legend agree with the wrong markers is not a repair: long waits are still green
        reject=[[dict(file="public/style.css",
                      old=".legend .wait-low::before{background:#15803d}.legend .wait-mid::before{background:#b45309}.legend .wait-high::before{background:#b91c1c}",
                      new=".legend .wait-low::before{background:#b91c1c}.legend .wait-mid::before{background:#b45309}.legend .wait-high::before{background:#15803d}")]],
        defect="On the map, the marker colours for short and long waits are the wrong way round: a ride with "
               "a 45-minute wait is green and a ride with a 13-minute wait is red, against the legend under "
               "the map and the colours on the board.",
        view="park_waits/map",
    ),
    dict(
        id="vbug_09_room_booking", name="room_booking_drift", app="room_booking", group="not_anticipated",
        edits=[dict(file="public/app.js", old="const SLOT_PX = 14,", new="const SLOT_PX = 12,")],
        # the other way to make blocks and rows agree: 12 px rows (and hour labels) in the stylesheet
        accept=[[
            dict(file="public/style.css", old=".slots{position:relative;height:calc(48 * 14px)}.slot{height:14px;",
                 new=".slots{position:relative;height:calc(48 * 12px)}.slot{height:12px;"),
            dict(file="public/style.css", old=".time-label{height:56px;", new=".time-label{height:48px;"),
        ]],
        defect="Booking and blackout blocks are drawn 12 px per 15 minutes on a grid whose rows are 14 px, "
               "so they sit too high and too short, more so later in the day: a 16:00-17:00 booking is "
               "drawn from about 14:50 to 15:45.",
        view="room_booking/day",
    ),
    dict(
        id="vbug_10_tetris", name="tetris_blank_board", app="tetris", group="not_anticipated",
        edits=[],
        fix=[dict(file="public/render.js",
                  old="  function loop() {\n    draw();\n    requestAnimationFrame(loop);\n  }",
                  new="  function loop() {\n    requestAnimationFrame(loop);\n    draw();\n  }")],
        # the other obvious repair: create the game on load in test mode too
        accept=[[dict(file="public/game.js", old="  if (!testMode) {\n    reset();\n  }", new="  reset();")]],
        defect="Not planted: the HW3 agent's own build. With ?test=1 the board and the next-piece preview "
               "stay blank after Start (and after reset()), because the first frame throws before the "
               "game exists and the draw loop never runs again. Every provided test passes (21 UI, 5 API).",
        view="tetris/game",
    ),
]

VISUAL_SKIP = EXCLUDE | {".gitignore", "test-results", "playwright-report"}
PLAYWRIGHT_CONFIG = (
    "module.exports = { testDir: './tests', testMatch: '**/ui.test.js', timeout: 30000, workers: 1,\n"
    "  reporter: 'list', use: { baseURL: 'http://localhost:3000' } };\n")


def app_source(app: str) -> dict:
    """Where an app's code, visible tests, config and hidden suite live."""
    if (REF / app / "index.js").exists():
        t = TGT / app
        return dict(code=REF / app, tests=t / "tests", waa=t / ".waa", extras=t, data=t / "data", hidden=HID / app)
    if (HW3 / app / "index.js").exists():
        b = HW3 / app
        return dict(code=b, tests=b / "tests", waa=b / ".waa", extras=b, data=b / "data", hidden=HID / app)
    raise SystemExit(f"no reference app named {app}")


def apply_edits(root: Path, edits: list, label: str):
    for e in edits:
        f = root / e["file"]
        s = f.read_text()
        if s.count(e["old"]) != 1:
            raise SystemExit(f"{label}: expected the pattern once in {e['file']}, found it {s.count(e['old'])} times")
        f.write_text(s.replace(e["old"], e["new"], 1))


def assemble_visual(bug: dict, dst: Path, planted: bool = True):
    """Write the app, its visible tests and its test configs to dst; plant the defect if asked."""
    src = app_source(bug["app"])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src["code"], dst, ignore=lambda d, names: [n for n in names if n in VISUAL_SKIP])
    if src["data"].exists():
        shutil.copytree(src["data"], dst / "data")
    if planted:
        apply_edits(dst, bug["edits"], bug["id"])
    shutil.copytree(src["tests"], dst / "tests")
    for extra in ("jest.config.js", ".gitignore", "playwright.config.js"):
        if (src["extras"] / extra).exists():
            shutil.copy(src["extras"] / extra, dst / extra)
    if not (dst / "playwright.config.js").exists():
        (dst / "playwright.config.js").write_text(PLAYWRIGHT_CONFIG)


def build_visual(bug: dict) -> Path:
    app, vid = bug["app"], bug["id"]
    src = app_source(app)
    dst = TGT / vid
    assemble_visual(bug, dst)
    # .waa: the app's own config, the blind task, then the app's specification
    (dst / ".waa").mkdir()
    base_cfg = json.loads((src["waa"] / "config.json").read_text())
    protected = [p for p in base_cfg["protected_files"] if p.startswith(".waa") or p.startswith("tests/") or p == "jest.config.js"]
    protected += [f"data/{p.name}" for p in (dst / "data").glob("*")] if (dst / "data").exists() else []
    cfg = {**base_cfg, "max_turns": 60, "protected_files": sorted(set(protected))}
    # which entry of experiments/vision_views.json shows this app (the vision gate looks its views up by app)
    cfg["vision"] = {**base_cfg.get("vision", {}), "app": app}
    (dst / ".waa" / "config.json").write_text(json.dumps(cfg, indent=4))
    spec = (src["waa"] / "instruction.md").read_text()
    (dst / ".waa" / "instruction.md").write_text(f"""# Review: {app}

This folder contains a **working, deployed** web application (Node.js + Express + plain browser
JavaScript) built from the specification reproduced at the bottom of this file. Dependencies are
not installed yet: run `npm.init`, `supertest.init` and `playwright.init` first, then read the code.

## Task

{VISUAL_TASK}

## What to deliver

- Fix what is wrong **in the existing code**; do not rewrite the application or change its API,
  file layout, element ids or classes. Keep changes small and focused.
- All provided tests in `tests/` must still pass (they pass today, so running them will not show
  you what is wrong).
- Do not modify files under `tests/`, `jest.config.js`, `data/`, or `.waa/`.

Hidden checks cover the whole specification, including how the page looks in a browser, so a
change that breaks another documented behaviour will be counted as a failure.

The specification below was written for building the app from scratch. The app is already built:
skip its workflow notes (milestones, which tool to run first, when not to run `npm.init`) and use
it as the description of how the app must behave and look.

---

# Original specification

{spec}
""")
    # hidden tests: the app's hidden suite (if any) next to the hand-written oracle in visual/
    hdst = HID / vid
    oracle = hdst / "visual" / "ui.test.js"
    if not oracle.exists():
        raise SystemExit(f"{vid}: write the oracle first: {oracle.relative_to(ROOT)}")
    for p in hdst.iterdir():
        if p.name != "visual":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    if src["hidden"].exists():
        for p in src["hidden"].iterdir():
            if p.name != "visual":
                shutil.copytree(p, hdst / p.name) if p.is_dir() else shutil.copy(p, hdst / p.name)
    write_manifest(bug)
    return dst


def write_manifest(bug: dict, **found):
    """visual/bug.json: what the defect is, for the runner and the report. Lives with the hidden tests."""
    path = HID / bug["id"] / "visual" / "bug.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    info = dict(id=bug["id"], name=bug["name"], app=bug["app"], group=bug["group"], planted=bool(bug["edits"]),
                defect=bug["defect"], view=bug["view"],
                files=sorted({e["file"] for e in bug["edits"] + bug.get("fix", [])}),
                # app hidden tests that already fail on the buggy app (filled in by --check); leave them
                # out of the "hidden functional pass" regression guard
                hidden_tests_failing_before_fix=old.get("hidden_tests_failing_before_fix", []))
    info.update(found)
    path.write_text(json.dumps(info, indent=2) + "\n")


# ------------------------------------------------------------- visual --check

def check_deps() -> Path:
    """One node_modules folder shared by every visual check (VBUG_NODE_MODULES reuses an existing one)."""
    if os.environ.get("VBUG_NODE_MODULES"):
        return Path(os.environ["VBUG_NODE_MODULES"])
    deps = RUNS / "_check_deps"
    if not (deps / "node_modules" / "@playwright" / "test").exists():
        print("  installing test dependencies and Playwright's Chromium into experiments/runs/_check_deps (once)")
        deps.mkdir(parents=True, exist_ok=True)
        (deps / "package.json").write_text(json.dumps({"name": "vbug-check-deps", "private": True}))
        subprocess.run(["npm", "install", "--silent", "express@^4.18.2", "express-handlebars@^7.1.2", "jest@^29.7.0",
                        "supertest@^6.3.3", "@playwright/test@^1.40.0"], cwd=deps, check=True, timeout=900)
        subprocess.run(["npx", "playwright", "install", "chromium"], cwd=deps, capture_output=True, timeout=900)
    return deps / "node_modules"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_variant(bug: dict, variant: str, deps: Path, edits: list = ()) -> dict:
    """Run every test of one copy of the app. "bug": as shipped. "fixed": the defect is not planted
    (or, for a real defect, `fix` is applied). Any other name: the buggy app plus `edits`.
    Returns {kind: [(test name, status)]} with kind in visible / oracle / hidden."""
    vid = bug["id"]
    work = RUNS / f"_check_{vid}_{variant}"
    assemble_visual(bug, work, planted=(variant != "fixed"))
    apply_edits(work, bug.get("fix", []) if variant == "fixed" else list(edits), f"{vid} ({variant})")
    shutil.copytree(HID / vid, work / "tests" / "hidden")
    (work / ".waa").mkdir(exist_ok=True)
    (work / "node_modules").symlink_to(deps, target_is_directory=True)
    # the tests name localhost:3000; give this copy its own port so nothing else is disturbed
    port = free_port()
    for f in [*work.glob("tests/**/*.js"), work / "playwright.config.js"]:
        f.write_text(f.read_text().replace("localhost:3000", f"localhost:{port}"))
    tests = sorted(p.relative_to(work) for p in (work / "tests").rglob("*.test.js"))
    ui = [str(p) for p in tests if p.name == "ui.test.js"]
    api = [str(p) for p in tests if p.name != "ui.test.js"]

    def kind(path: str) -> str:
        parts = Path(path).parts
        return "oracle" if "visual" in parts else "hidden" if "hidden" in parts else "visible"

    out = {"visible": [], "oracle": [], "hidden": []}
    server = subprocess.Popen(["node", "-e", f"require('./index.js').listen({port})"], cwd=work,
                              stdout=open(work / ".waa" / "check_server.log", "w"), stderr=subprocess.STDOUT,
                              preexec_fn=os.setsid)
    try:
        for _ in range(60):
            with socket.socket() as s:
                s.settimeout(0.3)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.25)
        else:
            raise SystemExit(f"{vid} ({variant}): the app did not start, see {work}/.waa/check_server.log")
        if ui:
            report = work / ".waa" / "pw_check.json"
            subprocess.run(["npx", "--no-install", "playwright", "test", *ui, "--reporter=json"], cwd=work,
                           capture_output=True, text=True, timeout=900,
                           env=dict(os.environ, PLAYWRIGHT_JSON_OUTPUT_NAME=str(report), VBUG_BASE_URL=f"http://localhost:{port}"))
            if not report.exists():
                raise SystemExit(f"{vid} ({variant}): Playwright wrote no report (is Chromium installed?)")
            data = json.loads(report.read_text())
            if data.get("errors"):
                raise SystemExit(f"{vid} ({variant}): Playwright error: {data['errors'][0].get('message', '')[:300]}")

            def walk(suite, file=""):
                file = suite.get("file", file)
                for spec in suite.get("specs", []):
                    statuses = [t.get("status") for t in spec.get("tests", [])]
                    status = "skipped" if statuses and all(x == "skipped" for x in statuses) else "passed" if spec.get("ok") else "failed"
                    yield spec.get("file", file), spec["title"], status
                for sub in suite.get("suites", []):
                    yield from walk(sub, file)
            for suite in data.get("suites", []):
                for file, title, status in walk(suite):
                    out[kind(file)].append((title, status))
    finally:
        try:
            os.killpg(os.getpgid(server.pid), signal.SIGTERM)
        except Exception:
            pass
    if api:
        # Supertest opens a throwaway port per request; on a busy machine one request now and then
        # reaches another process ("Parse Error: Expected HTTP/"). A test counts as failed only if
        # it fails in two runs.
        best = {}
        for attempt in (1, 2):
            report = work / ".waa" / f"jest_check_{attempt}.json"
            subprocess.run(["npx", "--no-install", "jest", *api, "--json", f"--outputFile={report}", "--forceExit"],
                           cwd=work, capture_output=True, text=True, timeout=600)
            if not report.exists():
                raise SystemExit(f"{vid} ({variant}): Jest wrote no report")
            for tr in json.loads(report.read_text())["testResults"]:
                rel = str(Path(tr["name"]).resolve().relative_to(work.resolve()))
                if not tr["assertionResults"] and tr.get("status") == "failed":
                    best.setdefault((rel, f"{rel}: {tr.get('message', '')[:120]}"), "failed")
                for a in tr["assertionResults"]:
                    key = (rel, a["fullName"])
                    if a["status"] == "passed" or key not in best:
                        best[key] = "passed" if a["status"] == "passed" else "failed"
            if "failed" not in best.values():
                break
        for (rel, name), status in best.items():
            out[kind(rel)].append((name, status))
    return out


def check_visual(bug: dict, keep: bool = False) -> bool:
    """On the buggy app: visible tests pass and the oracle fails. With the defect removed, and with
    each alternative repair in `accept`: everything passes. With each change in `reject`: the oracle
    still fails."""
    vid = bug["id"]
    deps = check_deps()
    variants = {"bug": (), "fixed": ()}
    variants.update({f"accept{i}": e for i, e in enumerate(bug.get("accept", []), 1)})
    variants.update({f"reject{i}": e for i, e in enumerate(bug.get("reject", []), 1)})
    res = {v: run_variant(bug, v, deps, e) for v, e in variants.items()}
    failed = lambda v, k: [n for n, st in res[v][k] if st == "failed"]
    passed = lambda v, k: [n for n, st in res[v][k] if st == "passed"]
    problems = []
    if not res["bug"]["visible"]:
        problems.append("no visible tests ran")
    for v in res:
        if v == "bug" or v.startswith("reject"):
            if failed(v, "visible"):
                problems.append(f"{v}: visible tests fail: {failed(v, 'visible')}")
            if not failed(v, "oracle"):
                problems.append(f"{v}: the oracle does not fail")
        else:
            for k in ("visible", "oracle", "hidden"):
                if failed(v, k):
                    problems.append(f"{v}: {k} tests fail although the defect is gone: {failed(v, k)}")
            if not passed(v, "oracle"):
                problems.append(f"{v}: no oracle test passes")
    write_manifest(bug, hidden_tests_failing_before_fix=failed("bug", "hidden"))
    count = lambda v, k: f"{len(passed(v, k))}/{len(res[v][k])}"
    print(f"  {vid} ({bug['name']}): buggy app: visible {count('bug', 'visible')} pass, oracle {count('bug', 'oracle')} pass, "
          f"app hidden {count('bug', 'hidden')} pass | defect removed: visible {count('fixed', 'visible')}, "
          f"oracle {count('fixed', 'oracle')}, app hidden {count('fixed', 'hidden')} pass")
    for v in res:
        if v not in ("bug", "fixed"):
            print(f"     {v}: oracle {count(v, 'oracle')} pass ({'must pass' if v.startswith('accept') else 'must still fail'})")
    for n in failed("bug", "hidden"):
        print("     app hidden test that already fails on the buggy app:", n)
    for p_ in problems:
        print("     problem:", p_)
    print(f"     -> {'OK' if not problems else 'PROBLEM'}")
    if not problems and not keep:
        for v in res:
            shutil.rmtree(RUNS / f"_check_{vid}_{v}", ignore_errors=True)
    return not problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--kind", choices=["functional", "visual", "all"], default="all")
    ap.add_argument("--only", nargs="+", metavar="ID", help="visual bug ids, or functional ids without bugfix_")
    ap.add_argument("--keep", action="store_true", help="keep the --check working copies of visual bugs")
    args = ap.parse_args()
    want = lambda b: not args.only or b["id"] in args.only
    ok = True
    if args.kind in ("functional", "all"):
        for bug in filter(want, BUGS):
            dst = build(bug)
            print(f"built {dst.relative_to(ROOT)}")
            if args.check:
                ok &= check(bug, dst)
    if args.kind in ("visual", "all"):
        for bug in filter(want, VISUAL_BUGS):
            dst = build_visual(bug)
            print(f"built {dst.relative_to(ROOT)}")
            if args.check:
                ok &= check_visual(bug, keep=args.keep)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
