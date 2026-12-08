"""
Synthetic runs for dashboard development and demos: no API key, no model.

    python -m waa.dashboard --demo                 # about 2 minutes
    python -m waa.dashboard --demo --demo-speed 5  # faster

Everything goes through the real EventLog, so the streams have the shape of real
runs (docs/EVENTS.md). `play` writes a team run: a planner, three tasks, failing
and passing tests, reviewer v2 verdicts with spec checks (two rejections and one
review that returns no verdict), a cheaper model for the coder, and long-term
memory (lessons retrieved at the start, stored at the end). `play_oneshot` writes
a one-shot run, which reports its usage only when it ends. `play_all`, used by
`--demo`, writes the one-shot run and then the team run into the same folder, so
both are in the page's Run list, and then `write_demo_score` leaves made-up test
reports for the Final score card. The content, token counts and prices are invented.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from waa.events import EventLog

SONNET = "us.anthropic.claude-sonnet-4-6"
HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
PRICES = {SONNET: (3.0, 15.0), HAIKU: (1.0, 5.0)}     # $ per million tokens (in, out), invented for the demo
ROLE_MODEL = {"coder": HAIKU}                         # every other role runs on SONNET
USAGE_KEYS = ("calls", "input_tokens", "output_tokens", "total_tokens", "latency_ms", "cost_usd")

CODER_TOOLS = ["fs.write", "fs.read", "fs.edit", "fs.ls", "npm.install", "npm.start",
               "supertest.run", "playwright.run"]
REVIEWER_TOOLS = ["fs.read", "fs.ls", "npm.install", "npm.start", "http.request", "supertest.run", "playwright.run"]

LESSONS_IN = [
    {"text": "Run npm.install before the first test run; supertest is not installed in a fresh working dir.",
     "scope": "general", "tags": ["npm", "tests"], "source": "pixel_board", "seen": 3, "created": "2026-12-01"},
    {"text": "Insert a moved item at the requested index; appending breaks every ordering test.",
     "scope": "api", "tags": ["ordering"], "source": "room_booking", "seen": 1, "created": "2026-12-02"},
]
LESSONS_OUT = [
    {"text": "Render a hint in an empty list or column; UI tests look for it.",
     "scope": "ui", "tags": ["empty-state"], "source": "demo", "seen": 1, "created": "2026-12-07"},
    {"text": "Return 404, not 200, when deleting an id that does not exist.",
     "scope": "api", "tags": ["errors"], "source": "demo", "seen": 1, "created": "2026-12-07"},
]

PLAN = [
    {"id": 1, "title": "REST API for boards and cards",
     "description": "Express server with in-memory boards, columns and cards.",
     "acceptance": ["tests/api.test.js passes", "Cards keep their order after a move"]},
    {"id": 2, "title": "Board page with drag and drop",
     "description": "Static page that renders columns and moves cards between them.",
     "acceptance": ["tests/ui.test.js passes"]},
    {"id": 3, "title": "Card editing and empty states",
     "description": "Rename and delete cards; show a hint in an empty column.",
     "acceptance": ["API and UI tests pass", "Empty columns show a hint"]},
]


# ------------------------------------------------------------- script helpers

def call(tool: str, arguments: Dict[str, Any], result: Optional[Dict[str, Any]] = None,
         error: Optional[str] = None, secs: float = 0.4, out_tokens: int = 90) -> Dict[str, Any]:
    return {"tool": tool, "arguments": arguments, "result": result or {}, "error": error,
            "secs": secs, "out_tokens": out_tokens}


def write(path: str, size: int) -> Dict[str, Any]:
    return call("fs.write", {"path": path, "content": f"<{size} characters of code>"},
                {"path": path, "bytes": size}, out_tokens=size // 4)


def run_tests(tool: str, test_file: str, passed: int, failed: int) -> Dict[str, Any]:
    total_key = "tests" if tool == "supertest.run" else "total"
    summary = {total_key: passed + failed, "passed": passed, "failed": failed}
    step = call(tool, {"test_file": test_file},
                {"passed": failed == 0, "summary": summary, "test_file": test_file, "stdout_len": 1840},
                secs=2.5)
    step["test"] = {"tool": tool, "test_file": test_file, "passed": failed == 0, "summary": summary}
    return step


def http(method: str, path: str, status: int) -> Dict[str, Any]:
    return call("http.request", {"method": method, "url": f"http://localhost:3000{path}"},
                {"status": status, "body_len": 180}, secs=0.3)


def check(rule: str, method: str, ok: bool, evidence: str) -> Dict[str, str]:
    """One reviewer v2 spec check."""
    return {"rule": rule, "method": method, "result": "pass" if ok else "fail", "evidence": evidence}


API, UI = ("supertest.run", "tests/api.test.js"), ("playwright.run", "tests/ui.test.js")


class _Sim:
    def __init__(self, working_dir: Path, speed: float, run_id: Optional[str] = None):
        self.log = EventLog(working_dir, run_id)
        self.speed = speed
        self.by_role: Dict[str, Dict[str, float]] = {}

    def wait(self, seconds: float):
        if self.speed > 0:
            time.sleep(seconds / self.speed)

    def emit(self, type: str, role: str = "orchestrator", task_id=None, round=None, **data):
        self.log.emit(type, role=role, task_id=task_id, round=round, data=data)

    def add_usage(self, role: str, usage: Dict[str, float]):
        totals = self.by_role.setdefault(role, dict.fromkeys(USAGE_KEYS, 0))
        for key in USAGE_KEYS:
            totals[key] = round(totals[key] + usage[key], 6)

    def agent_run(self, role: str, steps: List[Dict[str, Any]], tools: List[str],
                  task_id=None, round_no=None, final_text: str = "<terminate>"):
        """One role's run: run_start, one model turn per step, a closing turn, run_end."""
        tag = {"role": role, "task_id": task_id, "round": round_no}
        model = ROLE_MODEL.get(role, SONNET)
        price_in, price_out = PRICES[model]
        usage = dict.fromkeys(USAGE_KEYS, 0)
        self.emit("run_start", max_turns=40, tools=tools, **tag)
        for turn, step in enumerate(steps + [None], start=1):
            self.emit("llm_query", turn=turn, message_count=2 * turn, **tag)
            latency = 1.1 + 0.35 * (turn % 3)
            self.wait(latency)
            in_tok = 3200 + 1400 * turn
            if step is None:
                text, out_tok = final_text, max(12, len(final_text) // 4)
            else:
                text = "<tool_call>" + json.dumps({"tool": step["tool"], "arguments": step["arguments"]}) + "</tool_call>"
                out_tok = step["out_tokens"]
            cost = round(in_tok / 1e6 * price_in + out_tok / 1e6 * price_out, 6)
            self.emit("llm_response", turn=turn, text=text, is_tool_call=step is not None,
                      is_termination=step is None and final_text == "<terminate>",
                      usage={"input_tokens": in_tok, "output_tokens": out_tok,
                             "latency_ms": round(latency * 1000, 1), "cost_usd": cost}, **tag)
            for key, value in (("calls", 1), ("input_tokens", in_tok), ("output_tokens", out_tok),
                               ("total_tokens", in_tok + out_tok), ("latency_ms", latency * 1000),
                               ("cost_usd", cost)):
                usage[key] = round(usage[key] + value, 6)
            if step is None:
                break
            self.emit("tool_call", tool=step["tool"], arguments=step["arguments"], **tag)
            self.wait(step["secs"])
            self.emit("tool_result", tool=step["tool"], ok=step["error"] is None,
                      error=step["error"], result=step["result"], **tag)
            if "test" in step:
                self.emit("test_result", **step["test"], **tag)
        turns = len(steps) + 1
        self.emit("run_end", turns=turns, terminated=True,
                  usage={"model": model, "cost_is_estimate": True, **usage,
                         "role": role, "log": role, "turns": turns, "terminated": True}, **tag)
        self.add_usage(role, usage)

    def review(self, task_id: int, round_no: int, steps: List[Dict[str, Any]], verdict: str,
               summary: str, issues: Optional[List[Dict[str, str]]] = None,
               checks: Optional[List[Dict[str, str]]] = None):
        body = {"verdict": verdict, "summary": summary, "issues": issues or [], "checks": checks or []}
        self.agent_run("reviewer", steps, REVIEWER_TOOLS, task_id, round_no, final_text=json.dumps(body))
        self.emit("review_verdict", role="reviewer", task_id=task_id, round=round_no, **body)

    def review_without_verdict(self, task_id: int, round_no: int, steps: List[Dict[str, Any]]):
        """Reviewer v2 runs out of turns: the orchestrator records a REJECT marked `malformed`."""
        self.agent_run("reviewer", steps, REVIEWER_TOOLS, task_id, round_no,
                       final_text="I still need to start the server and try the page.")
        self.emit("review_verdict", role="reviewer", task_id=task_id, round=round_no,
                  verdict="REJECT", summary="Reviewer returned no structured verdict; task unverified.",
                  issues=[{"severity": "high", "where": "(task)",
                           "what": "The reviewer could not verify this task within its turn budget.",
                           "how_to_fix": "Make sure the server starts cleanly and the acceptance criteria are met."}],
                  malformed=True)

    def learn(self, lessons: List[Dict[str, Any]]):
        """The memory feature's lesson-writing call: an ordinary llm_response with role "memory"."""
        price_in, price_out = PRICES[SONNET]
        in_tok, out_tok, latency = 5200, 240, 2.2
        self.wait(latency)
        cost = round(in_tok / 1e6 * price_in + out_tok / 1e6 * price_out, 6)
        self.emit("llm_response", role="memory", turn=1, text=json.dumps({"lessons": [l["text"] for l in lessons]}),
                  is_tool_call=False, is_termination=False,
                  usage={"input_tokens": in_tok, "output_tokens": out_tok,
                         "latency_ms": round(latency * 1000, 1), "cost_usd": cost})
        self.emit("memory_stored", role="memory", lessons=lessons)
        self.add_usage("memory", {"calls": 1, "input_tokens": in_tok, "output_tokens": out_tok,
                                  "total_tokens": in_tok + out_tok, "latency_ms": latency * 1000, "cost_usd": cost})

    def code(self, task_id: int, round_no: int, steps: List[Dict[str, Any]]):
        self.agent_run("coder", steps, CODER_TOOLS, task_id, round_no)


# ----------------------------------------------------------------- the script

def play(working_dir: Path, speed: float = 1.0, run_id: Optional[str] = None) -> None:
    """Write one synthetic team run into `working_dir`. `speed` 0 means no pauses."""
    sim = _Sim(Path(working_dir), speed, run_id)
    started = time.time()
    sim.emit("team_start", config={"enabled": True, "max_review_rounds": 3, "reviewer_version": 2,
                                   "coder_model": HAIKU, "demo": True})
    sim.emit("note", text="Synthetic demo run from waa.dashboard.demo. Not real agent output.")
    sim.emit("memory_retrieved", query="Build a kanban board: boards, columns and cards with drag and drop.",
             lessons=LESSONS_IN)

    sim.agent_run("planner", [], [], final_text=json.dumps({"tasks": PLAN}))
    sim.emit("plan_created", role="planner", tasks=PLAN)

    def task(n: int, rounds):
        sim.emit("task_start", task_id=n, title=PLAN[n - 1]["title"], acceptance=PLAN[n - 1]["acceptance"])
        for round_no, do_round in enumerate(rounds, start=1):
            do_round(round_no)
        sim.emit("task_end", task_id=n, final="approved", rounds=len(rounds))

    # Task 1: rejected once for a card-ordering bug, then approved.
    def t1_r1(r):
        sim.code(1, r, [write("package.json", 420), write("server.js", 5200),
                        call("npm.install", {}, {"installed": True, "stdout_len": 2210}, secs=3.0),
                        call("npm.start", {}, {"port": 3000, "pid": 4242}, secs=1.0),
                        run_tests(*API, passed=3, failed=2)])
        sim.review(1, r, [call("fs.read", {"path": "server.js"}, {"path": "server.js", "content_len": 5200}),
                          run_tests(*API, passed=3, failed=2),
                          http("POST", "/api/cards/3/move", 200), http("DELETE", "/api/cards/999", 200)],
                   "REJECT", "Moving a card does not keep the order of the target column.",
                   [{"severity": "major", "where": "server.js: POST /api/cards/:id/move",
                     "what": "The card is appended instead of inserted at `position`.",
                     "how_to_fix": "Splice the card into the target column at the requested index."},
                    {"severity": "minor", "where": "server.js: DELETE /api/cards/:id",
                     "what": "Deleting a missing card returns 200.",
                     "how_to_fix": "Return 404 when the id is unknown."}],
                   [check("GET /api/boards/:id returns columns in creation order", "http.request", True,
                          "Three columns came back in the order they were created."),
                    check("A moved card is inserted at `position` in the target column", "http.request", False,
                          "Moved card 3 to position 0 of column 2; it came back last."),
                    check("DELETE /api/cards/:id returns 404 for an unknown id", "http.request", False,
                          "DELETE /api/cards/999 returned 200.")])

    def t1_r2(r):
        sim.code(1, r, [call("fs.edit", {"path": "server.js", "old_string": "column.cards.push(card)",
                                         "new_string": "column.cards.splice(position, 0, card)"},
                             {"path": "server.js", "replacements": 1}),
                        run_tests(*API, passed=5, failed=0)])
        sim.review(1, r, [run_tests(*API, passed=5, failed=0),
                          http("POST", "/api/cards/3/move", 200), http("DELETE", "/api/cards/999", 404)],
                   "APPROVE", "All API tests pass; ordering is correct.",
                   checks=[check("GET /api/boards/:id returns columns in creation order", "http.request", True,
                                 "Three columns came back in the order they were created."),
                           check("A moved card is inserted at `position` in the target column", "http.request", True,
                                 "Moved card 3 to position 0 of column 2; it came back first."),
                           check("DELETE /api/cards/:id returns 404 for an unknown id", "http.request", True,
                                 "DELETE /api/cards/999 returned 404.")])

    # Task 2: one failed tool call along the way; the first review runs out of turns
    # without a verdict (counted as a rejection), the second approves.
    def t2_r1(r):
        sim.code(2, r, [write("public/index.html", 1800), write("public/app.js", 6400),
                        call("fs.edit", {"path": "public/app.js", "old_string": "ondrop=", "new_string": "ondrop ="},
                             error="old_string not found in public/app.js"),
                        call("fs.read", {"path": "public/app.js"}, {"path": "public/app.js", "content_len": 6400}),
                        call("fs.edit", {"path": "public/app.js", "old_string": "el.ondrop =", "new_string": "el.addEventListener('drop',"},
                             {"path": "public/app.js", "replacements": 1}),
                        run_tests(*UI, passed=3, failed=0)])
        sim.review_without_verdict(2, r, [call("fs.read", {"path": "public/index.html"},
                                               {"path": "public/index.html", "content_len": 1800}),
                                          call("fs.read", {"path": "public/app.js"},
                                               {"path": "public/app.js", "content_len": 6410})])

    def t2_r2(r):
        sim.code(2, r, [run_tests(*UI, passed=3, failed=0)])
        sim.review(2, r, [run_tests(*UI, passed=3, failed=0),
                          call("fs.read", {"path": "public/app.js"}, {"path": "public/app.js", "content_len": 6410})],
                   "APPROVE", "Drag and drop works and the UI tests pass.",
                   checks=[check("Dropping a card on another column moves it there", "playwright.run", True,
                                 "tests/ui.test.js: 3 passed."),
                           check("The page loads the board from GET /api/boards/1", "fs.read", True,
                                 "public/app.js fetches /api/boards/1 on load.")])

    # Task 3: rejected once for a missing empty-state hint.
    def t3_r1(r):
        sim.code(3, r, [call("fs.edit", {"path": "server.js", "old_string": "// routes", "new_string": "// routes + PATCH"},
                             {"path": "server.js", "replacements": 1}, out_tokens=700),
                        write("public/app.js", 7900),
                        run_tests(*API, passed=5, failed=0), run_tests(*UI, passed=2, failed=1)])
        sim.review(3, r, [run_tests(*UI, passed=2, failed=1)],
                   "REJECT", "An empty column shows nothing instead of a hint.",
                   [{"severity": "major", "where": "public/app.js: renderColumn",
                     "what": "No placeholder is rendered when a column has zero cards.",
                     "how_to_fix": "Render a `.empty-hint` element when `cards.length === 0`."}],
                   [check("PATCH /api/cards/:id renames a card", "supertest.run", True, "tests/api.test.js: 5 passed."),
                    check("An empty column shows a hint", "playwright.run", False,
                          "tests/ui.test.js: 1 failed, no `.empty-hint` element in the empty column.")])

    def t3_r2(r):
        sim.code(3, r, [call("fs.edit", {"path": "public/app.js", "old_string": "cards.forEach(", "new_string": "if (!cards.length) hint(col); cards.forEach("},
                             {"path": "public/app.js", "replacements": 1}),
                        run_tests(*UI, passed=3, failed=0)])
        sim.review(3, r, [run_tests(*API, passed=5, failed=0), run_tests(*UI, passed=3, failed=0)],
                   "APPROVE", "Editing works and empty columns show a hint.",
                   checks=[check("PATCH /api/cards/:id renames a card", "supertest.run", True,
                                 "tests/api.test.js: 5 passed."),
                           check("An empty column shows a hint", "playwright.run", True,
                                 "tests/ui.test.js: 3 passed.")])

    task(1, [t1_r1, t1_r2])
    task(2, [t2_r1, t2_r2])
    task(3, [t3_r1, t3_r2])

    sim.learn(LESSONS_OUT)

    keys = ("calls", "input_tokens", "output_tokens", "total_tokens", "cost_usd")
    by_role = {role: {k: usage[k] for k in keys} for role, usage in sim.by_role.items()}
    total = {k: round(sum(u[k] for u in by_role.values()), 6) for k in keys}
    sim.emit("team_end", elapsed_sec=round(time.time() - started, 1), usage_by_role=by_role,
             usage_total={**total, "models": sorted(PRICES), "cost_is_estimate": True})


def play_oneshot(working_dir: Path, speed: float = 1.0, run_id: Optional[str] = None) -> None:
    """Write one synthetic one-shot run into `working_dir`: a single model call, no tools.

    Same events as waa/oneshot.py. The `llm_response` carries no usage; tokens and
    cost are only in `run_end`, which is the case the dashboard has to handle."""
    sim = _Sim(Path(working_dir), speed, run_id)
    tag = {"role": "oneshot"}
    files = {"package.json": 420, "server.js": 6100, "public/index.html": 1900, "public/app.js": 7200}
    price_in, price_out = PRICES[SONNET]
    in_tok, out_tok, latency = 2900, sum(files.values()) // 4, 6.0
    sim.emit("run_start", mode="oneshot", **tag)
    sim.emit("note", text="Synthetic demo run from waa.dashboard.demo. Not real agent output.", **tag)
    sim.emit("llm_query", turn=1, **tag)
    sim.wait(latency)
    sim.emit("llm_response", turn=1, chars=sum(files.values()), **tag)
    for path in files:
        sim.emit("tool_result", tool="fs.write", path=path, ok=True, **tag)
    sim.wait(1.0)
    sim.emit("run_end", turns=1, terminated=True,
             usage={"model": SONNET, "calls": 1, "input_tokens": in_tok, "output_tokens": out_tok,
                    "total_tokens": in_tok + out_tok, "latency_ms": round(latency * 1000, 1),
                    "cost_usd": round(in_tok / 1e6 * price_in + out_tok / 1e6 * price_out, 6),
                    "cost_is_estimate": True, "role": "oneshot", "log": "oneshot", "turns": 1, "terminated": True},
             **tag)


# What scoring would leave behind (waa/dashboard/score.py): the visible tests all pass,
# two hidden tests do not, although the reviewer approved every task.
VISIBLE_API = ["GET /api/board returns the three columns", "POST /api/cards adds a card to todo",
               "PATCH /api/cards/:id moves a card", "PATCH /api/cards/:id renames a card",
               "DELETE /api/cards/:id removes a card"]
VISIBLE_UI = ["the board shows three columns", "dragging a card moves it to another column",
              "an empty column shows a hint"]
HIDDEN_API = ["ids keep increasing after a delete", "a moved card lands at the requested index",
              "positions are renumbered in both columns", "a blank title is rejected with 400",
              "an unknown column is rejected with 400", "PATCH on an unknown id returns 404",
              "DELETE on an unknown id returns 404",
              ("a title longer than 200 characters is rejected with 400",
               "Error: expect(received).toBe(expected) // Object.is equality\n\nExpected: 400\nReceived: 201")]
HIDDEN_UI = ["cards load in order on start", "the column counts follow every move",
             "editing a title with Enter saves it", "Escape cancels an edit",
             "delete removes the card", "the board survives a page reload",
             ("a card dropped on its own column keeps its position",
              "Error: expect(locator).toHaveText(expected) failed\n\nLocator: locator('.column[data-column=\"todo\"] .card-title')\n"
              "Expected: [\"Write tests\", \"Ship it\"]\nReceived: [\"Ship it\", \"Write tests\"]")]


def write_demo_score(working_dir: Path) -> None:
    """Leave test reports in `.waa/` shaped like the ones experiments/run_experiments.py leaves
    after scoring a run (Jest --json for API tests, Playwright's json reporter for UI tests).
    No test ran: the titles and failures are invented, like the rest of the demo."""
    working_dir = Path(working_dir)
    waa = working_dir / ".waa"
    waa.mkdir(parents=True, exist_ok=True)
    split = lambda case: case if isinstance(case, tuple) else (case, None)

    def jest(file: str, suite: str, cases: List[Any]) -> Dict[str, Any]:
        rows = [{"ancestorTitles": [suite], "title": title, "fullName": f"{suite} {title}",
                 "status": "failed" if error else "passed", "failureMessages": [error] if error else []}
                for title, error in map(split, cases)]
        failed = sum(r["status"] == "failed" for r in rows)
        return {"numTotalTests": len(rows), "numPassedTests": len(rows) - failed, "numFailedTests": failed,
                "numRuntimeErrorTestSuites": 0, "startTime": round(time.time() * 1000), "success": failed == 0,
                "testResults": [{"name": str(working_dir / "tests" / file), "message": "",
                                 "status": "failed" if failed else "passed", "assertionResults": rows}]}

    def playwright(file: str, cases: List[Any]) -> Dict[str, Any]:
        specs = [{"title": title, "ok": not error, "file": file,
                  "tests": [{"status": "unexpected" if error else "expected",
                             "results": [{"status": "failed", "error": {"message": error}} if error
                                         else {"status": "passed"}]}]}
                 for title, error in map(split, cases)]
        failed = sum(not s["ok"] for s in specs)
        return {"suites": [{"title": file, "file": file, "specs": specs}], "errors": [],
                "stats": {"startTime": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                          "expected": len(specs) - failed, "unexpected": failed, "flaky": 0, "skipped": 0}}

    reports = {
        "jest_report_visible.json": jest("api.test.js", "Kanban API (visible)", VISIBLE_API),
        "pw_report_visible.json": playwright("ui.test.js", VISIBLE_UI),
        "jest_report_hidden.json": jest("hidden/api.test.js", "Kanban API (hidden)", HIDDEN_API),
        "pw_report_hidden.json": playwright("hidden/ui.test.js", HIDDEN_UI),
    }
    for name, report in reports.items():
        (waa / name).write_text(json.dumps(report, indent=1), encoding="utf-8")


def play_all(working_dir: Path, speed: float = 1.0) -> None:
    """The one-shot run, then the team run, as two runs in one folder (two run ids),
    then a made-up score for the folder."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    play_oneshot(working_dir, speed, run_id=f"{stamp}-1-oneshot")
    play(working_dir, speed, run_id=f"{stamp}-2-team")
    write_demo_score(working_dir)
