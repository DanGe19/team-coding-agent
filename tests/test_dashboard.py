"""Dashboard: folder discovery, tailing events.jsonl, HTTP API, demo streams, the final score
read from the scorer's test reports, the vision gate's screenshots, and the page's numbers
(static/model.js, run with Node). No browser needed."""
import json, os, shutil, subprocess, sys, tempfile, threading, unittest, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.dashboard import server as dashboard
from waa.dashboard.demo import HAIKU, SONNET, play, play_all, play_oneshot, write_demo_score
from waa.dashboard.score import guess_task, read_score, report_paths, reset_score, score_command
from waa.dashboard.server import discover, events_path, make_server, read_events, shot_path
from waa.events import EventLog, EVENT_TYPES


def write_lines(path: Path, run_id: str, count: int, mode: str = "w"):
    with open(path, mode, encoding="utf-8") as f:
        for i in range(1, count + 1):
            f.write(json.dumps({"seq": i, "run_id": run_id, "type": "note", "data": {"i": i}}) + "\n")


class TestDashboard(unittest.TestCase):
    def setUp(self):
        EventLog.reset_instances()
        self.root = Path(tempfile.mkdtemp(prefix="test_dashboard_")).resolve()
        self.run = self.root / "runs" / "kanban__team__r1"
        (self.run / ".waa").mkdir(parents=True)
        self.path = events_path(self.run)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_discover(self):
        write_lines(self.path, "A", 2)
        idle = self.root / "targets" / "kanban"                 # a working dir that has not run yet
        (idle / ".waa").mkdir(parents=True)
        for decoy in (self.root / "node_modules" / "pkg", self.run / "app" / "nested"):
            (decoy / ".waa").mkdir(parents=True)
            write_lines(events_path(decoy), "X", 1)

        found = discover([self.root])
        self.assertEqual([s["path"] for s in found], [self.run])        # only folders with a recorded run
        self.assertTrue(found[0]["name"].endswith("runs/kanban__team__r1"))
        self.assertTrue(found[0]["has_events"])

        explicit = discover([idle, self.root])                  # a named working dir is listed before its first event
        self.assertEqual({s["path"] for s in explicit}, {idle, self.run})
        self.assertFalse(next(s for s in explicit if s["path"] == idle)["has_events"])
        self.assertEqual(len({s["id"] for s in explicit}), 2)

    def test_tail_returns_only_complete_lines(self):
        write_lines(self.path, "A", 3)
        first = read_events(self.path)
        self.assertEqual([e["seq"] for e in first["events"]], [1, 2, 3])
        self.assertEqual(first["offset"], self.path.stat().st_size)
        self.assertFalse(first["reset"] or first["more"])

        with open(self.path, "a") as f:                         # the agent is halfway through writing a line
            f.write('{"seq": 4, "run_id": "A", "ty')
        partial = read_events(self.path, first["offset"], first["fid"])
        self.assertEqual((partial["events"], partial["offset"], partial["more"]), ([], first["offset"], False))

        with open(self.path, "a") as f:
            f.write('pe": "note", "data": {}}\nnot json\n')
        rest = read_events(self.path, first["offset"], first["fid"])
        self.assertEqual([e["seq"] for e in rest["events"]], [4])   # the bad line is skipped, not fatal
        self.assertEqual(rest["offset"], self.path.stat().st_size)
        self.assertFalse(rest["reset"])

    def test_replaced_file_resets(self):
        write_lines(self.path, "A", 5)
        old = read_events(self.path)
        for count in (2, 9):                                    # a new run, smaller or larger than the old offset
            write_lines(self.path, "B", count)
            new = read_events(self.path, old["offset"], old["fid"])
            self.assertTrue(new["reset"])
            self.assertEqual([e["run_id"] for e in new["events"]], ["B"] * count)
        self.path.unlink()
        gone = read_events(self.path, old["offset"], old["fid"])
        self.assertEqual((gone["events"], gone["offset"], gone["reset"]), ([], 0, True))
        self.assertFalse(read_events(self.path)["reset"])       # nothing was shown yet, nothing to clear

    def test_large_files_arrive_in_chunks(self):
        write_lines(self.path, "A", 40)
        original, dashboard.MAX_CHUNK = dashboard.MAX_CHUNK, 64     # smaller than one line
        try:
            seen, state, calls = [], {"offset": 0, "fid": "", "more": True}, 0
            while state["more"]:
                state = read_events(self.path, state["offset"], state["fid"])
                seen += [e["seq"] for e in state["events"]]
                calls += 1
                self.assertLess(calls, 100)
        finally:
            dashboard.MAX_CHUNK = original
        self.assertEqual(seen, list(range(1, 41)))              # nothing lost, nothing repeated
        self.assertGreater(calls, 2)

    def test_http_api(self):
        write_lines(self.path, "A", 3)
        server = make_server([self.root], port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def get(path):
            try:
                with urllib.request.urlopen(base + path, timeout=5) as res:
                    return res.status, res.headers.get_content_type(), res.read()
            except urllib.error.HTTPError as e:
                return e.code, e.headers.get_content_type(), e.read()

        try:
            status, ctype, body = get("/api/sources")
            sources = json.loads(body)["sources"]
            self.assertEqual((status, ctype, len(sources)), (200, "application/json", 1))
            self.assertNotIn("path", sources[0])
            source = urllib.parse.quote(sources[0]["id"], safe="")

            first = json.loads(get(f"/api/events?source={source}&offset=0")[2])
            self.assertEqual(len(first["events"]), 3)
            write_lines(self.path, "A", 2, mode="a")
            later = json.loads(get(f"/api/events?source={source}&offset={first['offset']}&fid={first['fid']}")[2])
            self.assertEqual((len(later["events"]), later["reset"]), (2, False))   # only what is new

            self.assertEqual(get("/api/events?source=nope")[0], 404)
            self.assertEqual(get(f"/api/events?source={source}&offset=abc")[0], 400)

            status, ctype, body = get("/")
            self.assertEqual((status, ctype), (200, "text/html"))
            self.assertIn(b"Mission control", body)
            for name in ("app.js", "model.js", "style.css"):
                self.assertEqual(get(f"/static/{name}")[0], 200)
            for path in ("/static/../server.py", "/static/server.py", "/static/", "/nothing"):
                self.assertEqual(get(path)[0], 404)             # only the whitelisted page files are served
        finally:
            server.shutdown()
            server.server_close()

    def test_demo_stream_matches_the_contract(self):
        play(self.run, speed=0)
        events = EventLog.read(self.run)
        self.assertTrue(all(e["type"] in EVENT_TYPES for e in events))
        self.assertEqual((events[0]["type"], events[-1]["type"]), ("team_start", "team_end"))
        self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))
        verdicts = [e["data"] for e in events if e["type"] == "review_verdict"]
        self.assertEqual([v["verdict"] for v in verdicts], ["REJECT", "APPROVE", "REJECT", "APPROVE", "REJECT", "APPROVE"])
        # reviewer v2: spec checks with evidence, and one review that returned no verdict
        self.assertEqual(events[0]["data"]["config"]["reviewer_version"], 2)
        self.assertEqual([v.get("malformed", False) for v in verdicts], [False, False, True, False, False, False])
        checks = [c for v in verdicts for c in v.get("checks", [])]
        self.assertEqual({c["result"] for c in checks}, {"pass", "fail"})
        self.assertTrue(all(c["rule"] and c["method"] and c["evidence"] for c in checks))
        self.assertTrue(all(any(c["result"] == "fail" for c in v["checks"]) == (v["verdict"] == "REJECT")
                            for v in verdicts if not v.get("malformed")))
        # per-role models: the coder runs on the cheaper one
        models = {e["role"]: e["data"]["usage"]["model"] for e in events if e["type"] == "run_end"}
        self.assertEqual(models, {"planner": SONNET, "coder": HAIKU, "reviewer": SONNET})
        self.assertEqual(events[0]["data"]["config"]["coder_model"], HAIKU)
        # memory: retrieved right after team_start, stored right before team_end
        self.assertEqual([e["type"] for e in events if e["type"].startswith("memory_")], ["memory_retrieved", "memory_stored"])
        self.assertEqual((events[2]["type"], events[-2]["type"], events[-2]["role"]), ("memory_retrieved", "memory_stored", "memory"))
        self.assertIn("memory", events[-1]["data"]["usage_by_role"])
        self.assertTrue(any(e["type"] == "test_result" and not e["data"]["passed"] for e in events))
        self.assertTrue(any(e["type"] == "tool_result" and not e["data"]["ok"] for e in events))
        # the running total the page adds up equals what the run reports at the end
        spent = sum(e["data"]["usage"]["cost_usd"] for e in events if e["type"] == "llm_response")
        self.assertAlmostEqual(spent, events[-1]["data"]["usage_total"]["cost_usd"], places=6)
        self.assertEqual(read_events(self.path)["events"], events)

    def test_demo_oneshot_stream_matches_oneshot_mode(self):
        play_oneshot(self.run, speed=0)
        events = EventLog.read(self.run)
        self.assertTrue(all(e["type"] in EVENT_TYPES for e in events))
        self.assertEqual((events[0]["type"], events[0]["data"]["mode"], events[-1]["type"]), ("run_start", "oneshot", "run_end"))
        self.assertEqual({e["role"] for e in events}, {"oneshot"})
        # as in waa/oneshot.py: the model call carries no usage, the run's end does
        response = next(e for e in events if e["type"] == "llm_response")
        self.assertNotIn("usage", response["data"])
        self.assertGreater(events[-1]["data"]["usage"]["cost_usd"], 0)

    def test_demo_writes_two_runs_into_one_folder(self):
        play_all(self.run, speed=0)
        events = EventLog.read(self.run)
        run_ids = list(dict.fromkeys(e["run_id"] for e in events))
        self.assertEqual(len(run_ids), 2)
        self.assertEqual([e["seq"] for e in events], list(range(1, len(events) + 1)))
        first, second = ([e for e in events if e["run_id"] == r] for r in run_ids)
        self.assertEqual((first[0]["type"], first[-1]["type"]), ("run_start", "run_end"))
        self.assertEqual((second[0]["type"], second[-1]["type"]), ("team_start", "team_end"))

    # ------------------------------------------------------------ final score
    # Report shapes below are cut down from real ones: Jest --json and Playwright's json
    # reporter, as experiments/run_experiments.py leaves them in <run>/.waa/ after scoring.

    def report(self, name: str, data):
        (self.run / ".waa" / name).write_text(data if isinstance(data, str) else json.dumps(data))

    def test_score_follows_the_runner_reports(self):
        hidden = self.root / "hidden_tests"
        for task in ("kanban", "shop_ops", "shop_ops_xl"):
            (hidden / task).mkdir(parents=True)
        self.assertEqual(read_score(self.run, "runs/kanban__team__r1", hidden),
                         {"scored": False, "scored_at": None, "sets": [],
                          "command": "python experiments/evaluate_dir.py runs/kanban__team__r1",
                          "app": False})                         # only .waa/ so far: nothing the scorer could run
        (self.run / "package.json").write_text("{}")
        self.assertTrue(read_score(self.run, "runs/kanban__team__r1", hidden)["app"])

        tests = self.run / "tests"
        self.report("jest_report_hidden.json", {
            "numPassedTests": 2, "numFailedTests": 1, "numRuntimeErrorTestSuites": 1, "startTime": 1796689170760,
            "testResults": [
                {"name": str(tests / "hidden" / "api.test.js"), "status": "failed", "message": "...",
                 "assertionResults": [
                     {"fullName": "Kanban API (hidden) ids increase", "title": "ids increase", "status": "passed", "failureMessages": []},
                     {"fullName": "Kanban API (hidden) rejects a long title", "title": "rejects a long title", "status": "failed",
                      "failureMessages": ["Error: \x1b[2mexpect(\x1b[22mreceived\x1b[2m).\x1b[22mtoBe(expected)\n\nExpected: 400\nReceived: 201\n    at Object.toBe (api.test.js:20:40)"]},
                     {"fullName": "Kanban API (hidden) deletes", "title": "deletes", "status": "passed", "failureMessages": []}]},
                {"name": str(tests / "hidden" / "extra.test.js"), "status": "failed", "assertionResults": [],
                 "message": "  ● Test suite failed to run\n\n    Cannot find module './not-there' from 'index.js'\n"}]})
        self.report("pw_report_hidden.json", {
            "errors": [],
            "stats": {"startTime": "2026-12-08T00:19:27.383Z", "expected": 1, "unexpected": 1, "flaky": 1, "skipped": 1},
            "suites": [{"title": "hidden/ui.test.js", "file": "hidden/ui.test.js", "specs": [
                {"title": "cards load", "ok": True, "file": "hidden/ui.test.js",
                 "tests": [{"status": "expected", "results": [{"status": "passed"}]}]},
                {"title": "delete removes the card", "ok": False, "file": "hidden/ui.test.js",
                 "tests": [{"status": "unexpected", "results": [{"status": "failed", "error": {"message": "Error: strict mode violation"}}]}]}],
                "suites": [{"title": "nested", "specs": [
                    {"title": "drag is stable", "ok": True, "file": "hidden/ui.test.js",
                     "tests": [{"status": "flaky", "results": [{"status": "failed", "error": {"message": "Timeout"}}, {"status": "passed"}]}]},
                    {"title": "skipped one", "ok": True, "file": "hidden/ui.test.js", "tests": [{"status": "skipped", "results": []}]}]}]}]})
        self.report("jest_report_visible.json", {"numPassedTests": 5, "numFailedTests": 0, "startTime": 1796689170000, "testResults": []})
        (tests / "nested").mkdir(parents=True)
        (tests / "ui.test.js").write_text("")                    # visible UI tests exist, but have no report
        (tests / "nested" / "more.test.js").write_text("")

        score = read_score(self.run, "runs/kanban__team__r1", hidden)
        self.assertTrue(score["scored"])
        self.assertEqual(score["scored_at"], 1796689167383)      # when the first report was started
        by_set = {s["set"]: s for s in score["sets"]}
        self.assertEqual([s["set"] for s in score["sets"]], ["hidden", "visible"])

        h = by_set["hidden"]                                     # counts as run_jest / run_playwright report them
        self.assertEqual((h["passed"], h["failed"], h["total"], h["broken"]), (3, 3, 6, 1))
        self.assertEqual(h["parts"], [{"kind": "api", "ran": True, "passed": 2, "failed": 1, "broken": 1},
                                      {"kind": "ui", "ran": True, "passed": 1, "failed": 2, "broken": 0}])
        self.assertEqual([(f["kind"], f["file"], f["title"]) for f in h["failures"]], [
            ("api", "hidden/api.test.js", "Kanban API (hidden) rejects a long title"),
            ("api", "hidden/extra.test.js", "The test file could not run"),
            ("ui", "hidden/ui.test.js", "delete removes the card"),
            ("ui", "hidden/ui.test.js", "drag is stable")])
        self.assertEqual(h["failures"][0]["detail"],             # colour codes stripped, first lines only
                         "Error: expect(received).toBe(expected) · Expected: 400 · Received: 201 · at Object.toBe (api.test.js:20:40)")
        self.assertEqual(h["failures"][1]["detail"], "Cannot find module './not-there' from 'index.js'")
        self.assertTrue(h["failures"][1]["broken"] and h["failures"][3]["flaky"])

        v = by_set["visible"]
        self.assertEqual((v["passed"], v["failed"], v["total"]), (5, 0, 5))
        self.assertEqual(v["parts"][1], {"kind": "ui", "ran": False, "passed": 0, "failed": 0, "broken": 0, "note": "did not run"})

        self.report("pw_report_visible.json", "{ not json")      # a report cut short does not break the page
        v = read_score(self.run, "x", hidden)["sets"][1]
        self.assertEqual((v["passed"], v["parts"][1]["ran"], v["parts"][1]["note"]), (5, False, "its report could not be read"))
        self.report("pw_report_visible.json", {"errors": [{"message": "Error: No tests found"}], "stats": {}, "suites": []})
        v = read_score(self.run, "x", hidden)["sets"][1]         # rewritten report is read again
        self.assertEqual((v["broken"], v["failures"][0]["title"]), (1, "Playwright could not run the tests"))

        # visual tests (vision tasks): hidden UI tests under tests/hidden/visual/, with a report of their own
        self.report("pw_report_hidden.json", {"errors": [], "stats": {"expected": 2, "unexpected": 0, "flaky": 0}, "suites": []})
        self.report("pw_report_visual.json", {
            "errors": [], "stats": {"startTime": "2026-12-08T00:19:40.000Z", "expected": 1, "unexpected": 1, "flaky": 0},
            "suites": [{"title": "hidden/visual/ui.test.js", "file": "hidden/visual/ui.test.js", "specs": [
                {"title": "card buttons do not cover the card title (1280px)", "ok": True, "file": "hidden/visual/ui.test.js",
                 "tests": [{"status": "expected", "results": [{"status": "passed"}]}]},
                {"title": "card buttons do not cover the card title (800px)", "ok": False, "file": "hidden/visual/ui.test.js",
                 "tests": [{"status": "unexpected", "results": [{"status": "failed", "error": {"message": "Error: 3 titles are covered"}}]}]}]}]})
        (tests / "hidden" / "visual").mkdir(parents=True)
        (tests / "hidden" / "visual" / "ui.test.js").write_text("")
        (tests / "hidden" / "api.test.js").write_text("")
        score = read_score(self.run, "x", hidden)
        self.assertEqual([s["set"] for s in score["sets"]], ["hidden", "visual", "visible"])
        h, vis = score["sets"][0], score["sets"][1]
        self.assertEqual((vis["passed"], vis["failed"], vis["total"]), (1, 1, 2))
        self.assertEqual(vis["parts"], [{"kind": "ui", "ran": True, "passed": 1, "failed": 1, "broken": 0}])
        self.assertEqual([(f["kind"], f["file"], f["title"], f["detail"]) for f in vis["failures"]], [
            ("ui", "hidden/visual/ui.test.js", "card buttons do not cover the card title (800px)", "Error: 3 titles are covered")])
        # the visual test file is not a hidden UI test that "did not run": hidden keeps its two reports
        self.assertEqual([(p["kind"], p["ran"]) for p in h["parts"]], [("api", True), ("ui", True)])
        (self.run / ".waa" / "pw_report_hidden.json").unlink()   # a vision task whose only hidden UI test is the visual one
        self.assertEqual([p["kind"] for p in read_score(self.run, "x", hidden)["sets"][0]["parts"]], ["api"])
        (self.run / ".waa" / "jest_report_hidden.json").unlink() # no other hidden test at all: the visual set stands alone
        self.assertEqual([s["set"] for s in read_score(self.run, "x", hidden)["sets"]], ["visual", "visible"])

        # the command names the task whenever evaluate_dir.py could not guess it from the folder name
        self.assertEqual([guess_task(n, hidden) for n in ("kanban__team__r1", "kanban-live", "shop_ops_xl-2", "shop_ops-2", "other")],
                         ["kanban", "kanban", "shop_ops_xl", "shop_ops", None])
        self.assertEqual(score_command(self.root / "kanban-live", "runs/kanban-live", hidden),
                         "python experiments/evaluate_dir.py runs/kanban-live kanban")
        self.assertEqual(score_command(self.root / "my run", "runs/my run", hidden),
                         "python experiments/evaluate_dir.py 'runs/my run' 'my run'")
        # no hidden test set for the task: still a command that can be pasted, never a placeholder
        self.assertEqual(score_command(self.root / "vbug_10_tetris__vision_haiku__r2", "runs/vbug_10_tetris__vision_haiku__r2", hidden),
                         "python experiments/evaluate_dir.py runs/vbug_10_tetris__vision_haiku__r2 vbug_10_tetris")

    def test_score_over_http_and_demo_score(self):
        write_lines(self.path, "A", 1)
        server = make_server([self.root], port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def score(source):
            with urllib.request.urlopen(f"{base}/api/score?source={urllib.parse.quote(source)}") as r:
                return json.loads(r.read())
        try:
            with urllib.request.urlopen(f"{base}/api/sources") as r:
                source = json.loads(r.read())["sources"][0]["id"]
            before = score(source)
            self.assertFalse(before["scored"])
            self.assertIn("evaluate_dir.py", before["command"])
            with self.assertRaises(urllib.error.HTTPError) as missing:
                score("../../etc")
            self.assertEqual(missing.exception.code, 404)

            play_all(self.run, speed=0)                          # ends by writing the demo's made-up reports
            after = score(source)
            self.assertEqual([(s["set"], s["passed"], s["total"]) for s in after["sets"]], [("hidden", 13, 15), ("visible", 8, 8)])
            self.assertEqual([f["kind"] for f in after["sets"][0]["failures"]], ["api", "ui"])
            self.assertNotIn("synthetic", after)
            last = EventLog.read(self.run)[-1]["ts"]             # scored after the run's last event
            self.assertGreaterEqual(after["scored_at"], datetime.fromisoformat(last).timestamp() * 1000 - 1)

            server.synthetic.add(self.run)                       # what --demo does for its folder
            marked = score(source)
            self.assertEqual((marked["synthetic"], marked["command"], marked["scored"]), (True, None, True))
        finally:
            server.shutdown()
            server.server_close()

    # ------------------------------------------------------------ screenshots

    def test_reset_deletes_the_test_reports_and_nothing_else(self):
        write_lines(self.path, "A", 1)
        waa = self.run / ".waa"
        names = ["jest_report_hidden.json", "pw_report_hidden.json", "pw_report_visual.json",
                 "jest_report_visible.json", "pw_report_visible.json"]
        self.assertEqual([p.name for p in report_paths(self.run)], names)
        keep = [waa / "events.jsonl", waa / "usage.json", waa / "pw_report_other.json", self.run / "jest_report_hidden.json"]

        def fill(which=names):
            for name in which:
                self.report(name, {"numPassedTests": 1, "numFailedTests": 0, "stats": {"expected": 1}})
        for path in keep[1:]:
            path.write_text("{}")
        fill()
        self.assertTrue(read_score(self.run, "x")["scored"])
        self.assertEqual(reset_score(self.run), names)
        self.assertFalse(read_score(self.run, "x")["scored"])
        self.assertEqual(reset_score(self.run), [])                  # nothing left to delete: not an error
        self.assertTrue(all(p.exists() for p in keep))

        server = make_server([self.root], port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def post(path, headers=None):
            request = urllib.request.Request(base + path, data=b"", method="POST", headers=headers or {})
            try:
                with urllib.request.urlopen(request) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        try:
            with urllib.request.urlopen(f"{base}/api/sources") as r:
                source = urllib.parse.quote(json.loads(r.read())["sources"][0]["id"])
            reset = f"/api/score/reset?source={source}"
            fill()
            self.assertEqual(post(reset, {"Origin": "http://elsewhere.example"})[0], 403)    # another site's page
            self.assertEqual(post("/api/score/reset?source=../../etc")[0], 404)
            self.assertEqual(post(f"/api/score?source={source}")[0], 404)                    # only the reset is a POST
            with self.assertRaises(urllib.error.HTTPError) as get:                           # and it is not a GET
                urllib.request.urlopen(base + reset)
            self.assertEqual(get.exception.code, 404)
            self.assertTrue(all((waa / n).exists() for n in names))                          # none of those deleted anything

            status, body = post(reset, {"Origin": base})                                     # the dashboard's own page
            self.assertEqual((status, body["scored"], body["sets"], body["removed"]), (200, False, [], names))
            self.assertIn("evaluate_dir.py", body["command"])
            self.assertFalse(any((waa / n).exists() for n in names))
            self.assertTrue(all(p.exists() for p in keep))
            self.assertEqual(post(reset)[1]["removed"], [])

            fill(names[:1])
            server.synthetic.add(self.run)                                                   # the demo's folder
            self.assertEqual(post(reset)[0], 400)
            self.assertTrue((waa / names[0]).exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_screenshots_are_served_only_from_the_shots_folder(self):
        """The Vision card shows the images that `screenshot` events name. The path comes from
        the page, so nothing but an image inside the run's own .waa/shots/ may be answered."""
        png = bytes.fromhex("89504e470d0a1a0a") + b"only the first bytes of a real image"
        write_lines(self.path, "A", 1)
        shots = self.run / ".waa" / "shots"
        shots.mkdir()
        (shots / "r1_board_1280_1.png").write_bytes(png)
        (shots / "r1 wide+view_800_1.JPG").write_bytes(png)      # a name that needs URL quoting
        (shots / "notes.txt").write_text("not an image")
        (self.run / ".waa" / "config.png").write_bytes(png)      # an image, but not a screenshot
        outside = self.root / "outside.png"
        outside.write_bytes(png)
        os.symlink(outside, shots / "link.png")                  # inside the folder by name only

        self.assertEqual(shot_path(self.run, ".waa/shots/r1_board_1280_1.png"), shots / "r1_board_1280_1.png")
        refused = [".waa/shots/notes.txt", ".waa/config.png", ".waa/events.jsonl", ".waa/shots/../config.png",
                   "../../outside.png", str(outside), ".waa/shots/link.png", ".waa/shots/missing.png",
                   ".waa/shots", "", "\x00.png"]
        for rel in refused:
            self.assertIsNone(shot_path(self.run, rel), rel)

        server = make_server([self.root], port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def get(source, rel):
            query = urllib.parse.urlencode({"source": source, "path": rel})
            try:
                with urllib.request.urlopen(f"{base}/api/shot?{query}", timeout=5) as res:
                    return res.status, res.headers.get_content_type(), res.read()
            except urllib.error.HTTPError as e:
                return e.code, e.headers.get_content_type(), e.read()
        try:
            with urllib.request.urlopen(f"{base}/api/sources") as r:
                source = json.loads(r.read())["sources"][0]["id"]
            self.assertEqual(get(source, ".waa/shots/r1_board_1280_1.png"), (200, "image/png", png))
            self.assertEqual(get(source, ".waa/shots/r1 wide+view_800_1.JPG"), (200, "image/jpeg", png))
            for rel in refused:
                self.assertEqual(get(source, rel)[:2], (404, "application/json"), rel)
            self.assertEqual(get("nope", ".waa/shots/r1_board_1280_1.png")[0], 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_page_model(self):
        """static/model.js turns events into every number the page shows; check it against the demo runs."""
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        play_all(self.run, speed=0)
        here = Path(__file__).resolve().parent
        score = self.root / "score.json"                         # what /api/score answers for the demo folder
        score.write_text(json.dumps(read_score(self.run, "runs/kanban__team__r1")))
        result = subprocess.run(
            ["node", str(here / "dashboard_model_check.mjs"),
             str(here.parent / "waa" / "dashboard" / "static" / "model.js"), str(self.path), str(score)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("dashboard model: ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
