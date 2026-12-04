"""
Long-term memory tests (mock LLM, no API).

Store     : saving, duplicate handling, ranking, corrupt files
Digest    : what a finished run looks like to the lesson writer
Agent     : lessons reach the prompt, new lessons are stored, cost is counted
Team mode : planner and coder see lessons, the reviewer stays independent
Runner    : run_experiments.py and run_memory_curve.py keep stores separate
"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from waa.agent import Agent
from waa.events import EventLog
from waa.llm import MockLanguageModel
from waa.memory import MemoryStore, build_digest, parse_lessons
from waa.team import TeamOrchestrator


def lesson(text, scope="general", tags=()):
    return {"text": text, "scope": scope, "tags": list(tags)}


def lessons_reply(*lessons):
    return "<lessons>" + json.dumps(list(lessons)) + "</lessons>"


BATCH = lesson("Read every test file once before writing code.", tags=["workflow"])
KANBAN = lesson("Renumber card positions in a column after deleting a card.", "specific",
                ["kanban", "cards", "positions"])
CANVAS = lesson("Flood fill on a pixel grid must stop when the colour is unchanged.", "specific",
                ["pixel", "fill", "grid"])


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="test_memory_"))
        self.store_path = self.tmp / "store" / "memory.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_project(self, name="app", instruction="Build a kanban board with cards.", **config):
        d = self.tmp / name
        (d / ".waa").mkdir(parents=True)
        cfg = {"llm_type": "mock", "max_turns": 10,
               "memory": {"enabled": True, "store": str(self.store_path)}}
        cfg.update(config)
        (d / ".waa" / "config.json").write_text(json.dumps(cfg))
        (d / ".waa" / "instruction.md").write_text(instruction)
        return d


class TestStore(TempDirTest):
    def test_lessons_survive_reload(self):
        MemoryStore(self.store_path).add([KANBAN], source="run1")
        saved = MemoryStore(self.store_path).lessons
        self.assertEqual([(x["text"], x["source"], x["seen"]) for x in saved], [(KANBAN["text"], "run1", 1)])

    def test_near_duplicate_is_counted_not_added(self):
        store = MemoryStore(self.store_path)
        store.add([BATCH], source="run1")
        added = store.add([lesson("Read every test file once before writing any code!")], source="run2")
        self.assertEqual(added, [])
        self.assertEqual([x["seen"] for x in MemoryStore(self.store_path).lessons], [2])

    def test_full_store_drops_least_seen_lesson(self):
        store = MemoryStore(self.store_path, max_lessons=2)
        store.add([BATCH], "r1")
        store.add([BATCH], "r2")
        store.add([KANBAN], "r3")
        store.add([CANVAS], "r4")
        self.assertEqual({x["text"] for x in store.lessons}, {BATCH["text"], CANVAS["text"]})

    def test_retrieve_matches_task_and_skips_unrelated_specifics(self):
        store = MemoryStore(self.store_path)
        store.add([CANVAS, BATCH, KANBAN], source="run1")
        got = [x["text"] for x in store.retrieve("A kanban board: cards have positions in a column", k=5)]
        self.assertEqual(got, [KANBAN["text"], BATCH["text"]])

    def test_retrieve_respects_k(self):
        store = MemoryStore(self.store_path)
        store.add([BATCH, KANBAN], source="run1")
        self.assertEqual(len(store.retrieve("kanban cards positions", k=1)), 1)

    def test_corrupt_store_is_reported_and_left_alone(self):
        self.store_path.parent.mkdir(parents=True)
        self.store_path.write_text("{oops")
        with self.assertRaisesRegex(ValueError, "memory.json"):
            MemoryStore(self.store_path)
        self.assertEqual(self.store_path.read_text(), "{oops")


class TestParseLessons(unittest.TestCase):
    def test_keeps_valid_entries_only(self):
        text = lessons_reply(KANBAN, {"scope": "general"}, "just a string", lesson("x" * 1000))
        self.assertEqual(parse_lessons(text), [KANBAN])

    def test_caps_number_of_lessons(self):
        many = [lesson(f"lesson number {i}") for i in range(9)]
        self.assertEqual(len(parse_lessons(lessons_reply(*many))), 5)

    def test_unparseable_reply_is_an_error(self):
        for bad in ("no block here", "<lessons>[{]</lessons>", '<lessons>{"text": "x"}</lessons>'):
            with self.assertRaises(ValueError):
                parse_lessons(bad)

    def test_empty_list_is_fine(self):
        self.assertEqual(parse_lessons("<lessons>[]</lessons>"), [])


def ev(type, role="agent", **data):
    return {"type": type, "role": role, "task_id": None, "round": None, "data": data}


def step(text, tokens):
    return ev("llm_response", text=text, usage={"input_tokens": tokens})


class TestDigest(unittest.TestCase):
    def test_shows_failure_with_the_diagnosis_that_followed(self):
        d = build_digest("Build it.", [
            ev("run_start"),
            step("edit", 100),
            ev("tool_call", tool="fs.edit", arguments={"path": "index.js"}),
            ev("tool_result", tool="fs.edit", ok=False, error="old_text not found"),
            step("The file uses tabs, so I will re-read it.", 200),
        ])
        self.assertIn("old_text not found", d)
        self.assertIn("The file uses tabs", d)

    def test_failing_tests_are_failures_although_the_tool_call_is_ok(self):
        d = build_digest("Build it.", [
            ev("run_start"),
            step("run", 100),
            ev("tool_call", tool="supertest.run", arguments={}),
            ev("tool_result", tool="supertest.run", ok=True, error="Some API tests failed"),
            ev("test_result", tool="supertest.run", passed=False, summary={"passed": 3, "failed": 2}),
            step("DELETE does not renumber.", 150),
        ])
        self.assertIn("2 failed", d)
        self.assertIn("DELETE does not renumber.", d)

    def test_shows_context_growth_per_step(self):
        d = build_digest("Build it.", [
            ev("run_start"),
            step("read", 1000),
            ev("tool_call", tool="fs.read", arguments={"path": "data/season.json"}),
            ev("tool_result", tool="fs.read", ok=True, error=None),
            step("ok", 61000),
        ])
        self.assertRegex(d, r"fs\.read data/season\.json.*\+60000 tokens")

    def test_growth_is_not_measured_across_role_runs(self):
        d = build_digest("Build it.", [
            ev("run_start", role="coder"),
            step("stop", 1000),
            ev("tool_call", role="coder", tool="npm.stop", arguments={}),
            ev("tool_result", role="coder", tool="npm.stop", ok=True, error=None),
            ev("run_start", role="reviewer"),
            step("read", 90000),
        ])
        self.assertNotIn("tokens)", d)

    def test_includes_reviewer_issues(self):
        d = build_digest("Build it.", [ev("review_verdict", role="reviewer", verdict="REJECT", summary="Wrong port.",
                                          issues=[{"where": "app.js", "what": "port is 8080", "how_to_fix": "use 3000"}])])
        self.assertIn("port is 8080", d)

    def test_long_runs_are_bounded(self):
        events = [ev("run_start")]
        for i in range(500):
            events += [step("x" * 500, i), ev("tool_call", tool="fs.read", arguments={"path": "p" * 300}),
                       ev("tool_result", tool="fs.read", ok=False, error="e" * 5000)]
        self.assertLess(len(build_digest("spec " * 5000, events)), 20000)


class TestAgentMemory(TempDirTest):
    WRITE = '<tool_call>{"tool": "fs.write", "arguments": {"path": "a.txt", "content": "hi"}}</tool_call>'

    def run_agent(self, project, *responses):
        llm = MockLanguageModel(responses=list(responses))
        agent = Agent(project, llm=llm)
        agent.run()
        return agent, llm

    def test_lessons_from_one_run_reach_the_next_prompt(self):
        self.run_agent(self.make_project("first"), self.WRITE, "<terminate>", lessons_reply(KANBAN))
        second = self.make_project("second")
        agent, _ = self.run_agent(second, "<terminate>", lessons_reply())
        self.assertIn(KANBAN["text"], agent.build_messages()[0]["content"])
        got = EventLog.read(second, types=["memory_retrieved"])
        self.assertEqual([x["text"] for x in got[0]["data"]["lessons"]], [KANBAN["text"]])

    def test_stored_event_lists_new_lessons(self):
        p = self.make_project()
        self.run_agent(p, "<terminate>", lessons_reply(KANBAN))
        stored = EventLog.read(p, types=["memory_stored"])
        self.assertEqual([x["text"] for x in stored[0]["data"]["lessons"]], [KANBAN["text"]])

    def test_lesson_call_is_counted_in_usage_and_events(self):
        p = self.make_project()
        _, llm = self.run_agent(p, "<terminate>", lessons_reply(KANBAN))
        usage = json.loads((p / ".waa" / "usage.json").read_text())
        self.assertEqual([u["role"] for u in usage], ["agent", "memory"])
        self.assertEqual(sum(u["total_tokens"] for u in usage), llm.usage.snapshot()["total_tokens"])
        calls = EventLog.read(p, types=["llm_response"])
        self.assertEqual([c["role"] for c in calls], ["agent", "memory"])

    def test_disabled_memory_changes_nothing(self):
        p = self.make_project(memory={"enabled": False, "store": str(self.store_path)})
        MemoryStore(self.store_path).add([KANBAN], "old")
        agent, llm = self.run_agent(p, "<terminate>")
        self.assertEqual(llm.call_count, 1)
        self.assertNotIn(KANBAN["text"], agent.build_messages()[0]["content"])
        self.assertEqual(EventLog.read(p, types=["memory_retrieved", "memory_stored"]), [])

    def test_frozen_memory_is_read_but_not_written(self):
        MemoryStore(self.store_path).add([KANBAN], "old")
        before = self.store_path.read_text()
        p = self.make_project(memory={"enabled": True, "learn": False, "store": str(self.store_path)})
        agent, llm = self.run_agent(p, "<terminate>")
        self.assertIn(KANBAN["text"], agent.build_messages()[0]["content"])
        self.assertEqual(llm.call_count, 1)
        self.assertEqual(self.store_path.read_text(), before)

    def test_bad_lesson_reply_does_not_break_the_run(self):
        p = self.make_project()
        self.run_agent(p, "<terminate>", "sorry, no lessons")
        self.assertFalse(self.store_path.exists())
        self.assertIn("memory", (p / ".waa" / "agent.log").read_text().lower())
        self.assertEqual(len(json.loads((p / ".waa" / "usage.json").read_text())), 2)  # still paid for


class TestTeamMemory(TempDirTest):
    PLAN = ('<plan>[{"id": 1, "title": "T", "description": "Create a file.", "acceptance": []}]</plan>\n<terminate>')
    APPROVE = '<verdict>{"verdict": "APPROVE", "summary": "", "issues": []}</verdict>\n<terminate>'

    def test_planner_and_coder_see_lessons_and_team_learns_once(self):
        MemoryStore(self.store_path).add([KANBAN], "old")
        p = self.make_project(team={"enabled": True})
        llm = MockLanguageModel(responses=[self.PLAN, "<terminate>", self.APPROVE, lessons_reply(BATCH)])
        summary = TeamOrchestrator(p, llm=llm).run()

        self.assertEqual(llm.call_count, 4)
        logs = p / ".waa" / "logs"
        self.assertIn(KANBAN["text"], (logs / "planner.log").read_text())
        self.assertIn(KANBAN["text"], (logs / "coder_t1_r1.log").read_text())
        self.assertNotIn(KANBAN["text"], (logs / "reviewer_t1_r1.log").read_text())
        self.assertEqual(len(EventLog.read(p, types=["memory_retrieved"])), 1)
        self.assertEqual(len(MemoryStore(self.store_path).lessons), 2)
        self.assertEqual(summary["usage_by_role"]["memory"]["calls"], 1)
        self.assertEqual(summary["usage_total"]["calls"], 4)


class TestRunners(TempDirTest):
    def script(self, name, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "experiments" / name), *args, "--dry-run",
             "--runs-dir", str(self.tmp / "runs"), "--results-dir", str(self.tmp / "results")],
            capture_output=True, text=True, timeout=600)

    def test_ablation_runs_use_a_frozen_store(self):
        MemoryStore(self.store_path).add([BATCH], "training")
        before = self.store_path.read_text()
        out = self.script("run_experiments.py", "--targets", "kanban", "--settings", "baseline", "memory",
                          "--repeats", "1", "--memory-store", str(self.store_path))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.store_path.read_text(), before)
        rows = [json.loads(x) for x in (self.tmp / "results" / "results.jsonl").read_text().splitlines()]
        self.assertEqual({r["setting"]: r["lessons_used"] for r in rows}, {"baseline": 0, "memory": 1})

    def test_ablation_refuses_memory_without_a_store(self):
        out = self.script("run_experiments.py", "--targets", "kanban", "--settings", "memory",
                          "--repeats", "1", "--memory-store", str(self.store_path))
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("memory store", (out.stdout + out.stderr).lower())

    def test_curve_shares_one_store_per_sequence(self):
        out = self.script("run_memory_curve.py", "--sequence", "kanban", "pixel_board", "--repeats", "2")
        self.assertEqual(out.returncode, 0, out.stderr)
        with open(self.tmp / "results" / "memory_curve.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 8)  # 2 tasks x off/on x 2 repeats
        stores = {}
        for r in rows:
            cfg = json.loads((self.tmp / "runs" / r["run_name"] / ".waa" / "config.json").read_text())
            if r["setting"] == "memory":
                stores.setdefault(r["repeat"], set()).add(cfg["memory"]["store"])
            else:
                self.assertFalse(cfg["memory"]["enabled"])
        self.assertEqual([len(s) for s in stores.values()], [1, 1])
        self.assertNotEqual(stores["1"], stores["2"])
        self.assertEqual([r["step"] for r in rows if r["setting"] == "memory" and r["repeat"] == "1"], ["1", "2"])

        again = self.script("run_memory_curve.py", "--sequence", "kanban", "pixel_board", "--repeats", "2")
        self.assertIn("8 already done", again.stdout)

    def test_curve_refuses_a_different_order_on_resume(self):
        self.script("run_memory_curve.py", "--sequence", "kanban", "pixel_board", "--repeats", "1")
        out = self.script("run_memory_curve.py", "--sequence", "pixel_board", "kanban", "--repeats", "1")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("order", out.stderr)

    def test_rerun_of_a_step_forgets_lessons_of_the_interrupted_attempt(self):
        stores = self.tmp / "results" / "memory_stores"
        for name in ("r1.json", "r1_after1.json"):  # left behind by a crash before the row was written
            MemoryStore(stores / name).add([KANBAN], "kanban__memory__r1")
        self.script("run_memory_curve.py", "--sequence", "kanban", "pixel_board", "--repeats", "1",
                    "--settings", "memory")
        rows = [r for r in csv.DictReader(open(self.tmp / "results" / "memory_curve.csv", newline=""))]
        self.assertEqual([r["lessons_used"] for r in rows], ["0", "0"])

    def test_dry_run_defaults_stay_out_of_the_real_results(self):
        sys.path.insert(0, str(ROOT / "experiments"))
        import run_memory_curve
        real = run_memory_curve.parse_args(["--sequence", "kanban"])
        dry = run_memory_curve.parse_args(["--sequence", "kanban", "--dry-run"])
        self.assertNotEqual(real.results_dir, dry.results_dir)
        self.assertIn("runs", Path(dry.results_dir).parts)  # git-ignored


if __name__ == "__main__":
    unittest.main()
