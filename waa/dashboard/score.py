"""
The final score of a run folder: what the visible, hidden and visual tests said after the agent finished.

Scoring is not part of a run and writes no events. `experiments/run_experiments.py` and
`experiments/evaluate_dir.py` run the tests afterwards and leave the test runners' own
reports in the run folder:

    .waa/jest_report_{visible,hidden}.json   Jest's --json output          (API tests)
    .waa/pw_report_{visible,hidden}.json     Playwright's json reporter    (UI tests)
    .waa/pw_report_visual.json               Playwright's json reporter    (visual tests)

The visual tests are the hidden UI tests under tests/hidden/visual/: each measures the page
for the visual defect of a vision task (vbug_*). The runner counts them apart from the other
hidden tests, so they are a set of their own here. A folder without them has no such report.

read_score() turns those files into the small summary the page draws. It only reads.
It also says whether the folder holds an app (`app`): a folder with no package.json, such
as a sample run that keeps only `.waa/`, has no test runner, so the scorer runs nothing there.
reset_score() deletes those report files, and nothing else, so the folder reads as not scored.
Counts follow run_jest() / run_playwright() in run_experiments.py, so they agree with
results.csv. One thing is added: a test file that could not even load counts as 0 passed
and 0 failed there, so it is reported here as `broken`, with the reason.
"""
import json
import re
import shlex
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

SETS = ("hidden", "visual", "visible")
KINDS = {"api": "jest_report", "ui": "pw_report"}
SET_KINDS = {"visual": ("ui",)}      # the visual tests are Playwright tests only
HIDDEN_TESTS = Path(__file__).resolve().parents[2] / "experiments" / "hidden_tests"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_cache: Dict[str, Any] = {}       # report path -> (mtime, size, parsed part)


def _detail(message: Any, lines: int = 4, limit: int = 320) -> str:
    """The first few lines of a test runner's failure text, without terminal colours."""
    text = _ANSI.sub("", str(message or ""))
    parts = [ln.strip() for ln in text.splitlines() if ln.strip() and "Test suite failed to run" not in ln]
    return " · ".join(parts[:lines])[:limit]


def _jest(data: Dict[str, Any], tests_dir: Path) -> Dict[str, Any]:
    failures: List[Dict[str, str]] = []
    broken = 0
    for suite in data.get("testResults") or []:
        name = Path(str(suite.get("name", "")))
        try:
            file = name.relative_to(tests_dir).as_posix()
        except ValueError:
            file = name.name
        cases = suite.get("assertionResults") or []
        if suite.get("status") == "failed" and not cases:      # the file itself could not run
            broken += 1
            failures.append({"file": file, "title": "The test file could not run",
                             "detail": _detail(suite.get("message")), "broken": True})
        for case in cases:
            if case.get("status") == "failed":
                failures.append({"file": file, "title": str(case.get("fullName") or case.get("title") or ""),
                                 "detail": _detail((case.get("failureMessages") or [""])[0])})
    start = data.get("startTime")
    return {"passed": int(data.get("numPassedTests", 0)), "failed": int(data.get("numFailedTests", 0)),
            "broken": broken, "failures": failures,
            "started": start / 1000.0 if isinstance(start, (int, float)) else None}


def _playwright(data: Dict[str, Any], tests_dir: Path) -> Dict[str, Any]:
    failures: List[Dict[str, str]] = []

    def walk(suite: Dict[str, Any]):
        for spec in suite.get("specs") or []:
            for test in spec.get("tests") or []:
                if test.get("status") in ("expected", "skipped"):
                    continue
                results = test.get("results") or [{}]
                error = results[-1].get("error") or {}
                failures.append({"file": str(spec.get("file") or suite.get("file") or ""),
                                 "title": str(spec.get("title") or ""), "detail": _detail(error.get("message")),
                                 **({"flaky": True} if test.get("status") == "flaky" else {})})
        for child in suite.get("suites") or []:
            walk(child)

    for suite in data.get("suites") or []:
        walk(suite)
    errors = data.get("errors") or []          # the runner failed before any test: bad config, no tests found
    for error in errors:
        failures.append({"file": "", "title": "Playwright could not run the tests",
                         "detail": _detail((error or {}).get("message")), "broken": True})
    stats = data.get("stats") or {}
    started = None
    try:
        started = datetime.fromisoformat(str(stats.get("startTime", "")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        pass
    return {"passed": int(stats.get("expected", 0)),
            "failed": int(stats.get("unexpected", 0)) + int(stats.get("flaky", 0)),
            "broken": len(errors), "failures": failures, "started": started}


def _part(report: Path, kind: str, tests_dir: Path) -> Optional[Dict[str, Any]]:
    """One report file as {kind, ran, passed, failed, broken, failures, at}; None if it is not there."""
    try:
        st = report.stat()
    except OSError:
        return None
    hit = _cache.get(str(report))
    if hit and hit[0] == st.st_mtime and hit[1] == st.st_size:
        return hit[2]
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        part = (_jest if kind == "api" else _playwright)(data, tests_dir)
        part = {"kind": kind, "ran": True, **part}
        part["at"] = part.pop("started") or st.st_mtime
        for failure in part["failures"]:
            failure["kind"] = kind
    except (OSError, ValueError, TypeError, AttributeError):
        part = {"kind": kind, "ran": False, "passed": 0, "failed": 0, "broken": 0, "failures": [],
                "at": st.st_mtime, "note": "its report could not be read"}
    _cache[str(report)] = (st.st_mtime, st.st_size, part)
    return part


def _test_kinds(working_dir: Path, which: str) -> List[str]:
    """Which kinds of test files the folder holds for a set, the way evaluate() collects them."""
    tests = working_dir / "tests"
    base = tests if which == "visible" else tests / "hidden"
    kinds = set()
    if base.is_dir():
        for path in base.rglob("*.test.js"):
            parts = path.relative_to(tests).parts
            ui = path.name == "ui.test.js"
            if which == "visible":
                if "hidden" in parts:
                    continue
            elif (ui and "visual" in parts) != (which == "visual"):
                continue                 # a UI test under hidden/visual/ belongs to the visual set only
            kinds.add("ui" if ui else "api")
    return sorted(kinds)


def guess_task(folder_name: str, hidden_root: Path = HIDDEN_TESTS) -> Optional[str]:
    """The hidden test set a run folder belongs to: `kanban__team__r1` and `kanban-live` are both kanban."""
    try:
        names = [p.name for p in hidden_root.iterdir() if p.is_dir()]
    except OSError:
        return None
    first = folder_name.split("__")[0]
    if first in names:
        return first
    matches = [n for n in names if folder_name.startswith(n)]
    return max(matches, key=len) if matches else None


def score_command(working_dir: Path, label: str, hidden_root: Path = HIDDEN_TESTS) -> str:
    """The command that scores this folder. evaluate_dir.py takes the task from the folder name
    (the part before `__`), so the task is spelled out whenever that guess would miss. A folder
    that matches no hidden test set gets the name evaluate_dir.py would use for it, so the
    command can be pasted as it is; only the visible tests run for such a folder."""
    task = guess_task(working_dir.name, hidden_root)
    command = f"python experiments/evaluate_dir.py {shlex.quote(label)}"
    first = working_dir.name.split("__")[0]
    if task is None:
        return f"{command} {shlex.quote(first)}"
    return command if task == first else f"{command} {task}"


def report_paths(working_dir: Path) -> List[Path]:
    """Every report file read_score() looks for in a folder, whether it is there or not."""
    waa = Path(working_dir) / ".waa"
    return [waa / f"{KINDS[kind]}_{which}.json" for which in SETS for kind in SET_KINDS.get(which, tuple(KINDS))]


def reset_score(working_dir: Path) -> List[str]:
    """Delete the folder's test reports, so that it reads as not scored. Returns the names of
    the files removed. The app, its tests, the events and results.csv are not touched; scoring
    the folder again writes new reports. A report that cannot be deleted raises OSError."""
    removed = []
    for report in report_paths(working_dir):
        try:
            report.unlink()
        except FileNotFoundError:
            continue
        _cache.pop(str(report), None)
        removed.append(report.name)
    return removed


def read_score(working_dir: Path, label: Optional[str] = None, hidden_root: Path = HIDDEN_TESTS) -> Dict[str, Any]:
    working_dir = Path(working_dir)
    tests_dir = working_dir / "tests"
    out: Dict[str, Any] = {"scored": False, "scored_at": None, "sets": [],
                           "command": score_command(working_dir, label or str(working_dir), hidden_root),
                           "app": (working_dir / "package.json").is_file()}
    times: List[float] = []
    for which in SETS:
        parts = []
        for kind in SET_KINDS.get(which, tuple(KINDS)):
            part = _part(working_dir / ".waa" / f"{KINDS[kind]}_{which}.json", kind, tests_dir)   # see report_paths()
            if part is not None:
                parts.append(part)
                times.append(part["at"])
        if not parts:
            continue
        for kind in _test_kinds(working_dir, which):      # test files are there, but no report for them
            if all(p["kind"] != kind for p in parts):
                parts.append({"kind": kind, "ran": False, "passed": 0, "failed": 0, "broken": 0,
                              "failures": [], "note": "did not run"})
        passed = sum(p["passed"] for p in parts)
        failed = sum(p["failed"] for p in parts)
        out["sets"].append({
            "set": which, "passed": passed, "failed": failed, "total": passed + failed,
            "broken": sum(p["broken"] for p in parts),
            "parts": [{k: p[k] for k in ("kind", "ran", "passed", "failed", "broken", "note") if k in p} for p in parts],
            "failures": [f for p in parts for f in p["failures"]],
        })
    if out["sets"]:
        out["scored"] = True
        out["scored_at"] = round(min(times) * 1000)       # when scoring began, in epoch ms
    return out
