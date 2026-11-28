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
"""
import argparse
import json
import shutil
import subprocess
import sys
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    ok = True
    for bug in BUGS:
        dst = build(bug)
        print(f"built {dst.relative_to(ROOT)}")
        if args.check:
            ok &= check(bug, dst)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
