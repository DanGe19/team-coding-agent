"""Vision, part 5: the experiment runner's vision setting, visual-oracle split and result columns
(mock LLM, no API calls, no browsers)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "experiments"))
import run_experiments as runner  # noqa: E402
from summarize import load  # noqa: E402

VISION_COLUMNS = ["visual_passed", "visual_failed", "turns", "hit_turn_limit", "gate_fired", "vision_rounds",
                  "vision_issues", "vision_verdict", "vision_cost_usd"]


class TestRunnerPieces(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_runner_"))
        (self.dir / ".waa").mkdir()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, name, data):
        (self.dir / ".waa" / name).write_text(json.dumps(data))

    def test_settings_and_columns(self):
        self.assertEqual(runner.SETTINGS["vision_haiku"],
                         {"team.enabled": False, "vision.enabled": True, "memory.enabled": False,
                          "model": runner.HAIKU})
        for column in VISION_COLUMNS:
            self.assertIn(column, runner.CSV_FIELDS)
        self.assertEqual(runner.CSV_FIELDS[-1], "notes")
        # a task's own vision settings survive the patch that switches the gate on
        cfg = {"vision": {"app": "park_waits"}}
        for key, value in runner.SETTINGS["vision_haiku"].items():
            runner.set_nested(cfg, key, value)
        self.assertEqual(cfg["vision"], {"app": "park_waits", "enabled": True})
        # outputs of an earlier run are never copied into a new run
        self.assertTrue({"vision.json", "shots"} <= runner.EXCLUDE)

    def test_vision_app_is_filled_in_for_build_and_bug_tasks(self):
        cfg = {"vision": {"enabled": True}}
        runner.set_vision_app(cfg, "park_waits")
        self.assertEqual(cfg["vision"]["app"], "park_waits")
        cfg = {"vision": {"enabled": True, "app": "snake"}}
        runner.set_vision_app(cfg, "vbug_06_snake")             # a task that names its app keeps it
        self.assertEqual(cfg["vision"]["app"], "snake")
        for task, app in (("bugfix_kanban_delete_gap", "kanban"), ("bugfix_park_closed_queue", "park_waits"),
                          ("bugfix_pixel_redo_stale", "pixel_board")):
            cfg = {"vision": {"enabled": True}}
            runner.set_vision_app(cfg, task)                    # a functional bug task: the views of its app
            self.assertEqual(cfg["vision"]["app"], app)
        cfg = {"vision": {"enabled": True}}
        runner.set_vision_app(cfg, "bugfix_no_such_bug")        # unknown task: home page only
        self.assertNotIn("app", cfg["vision"])
        cfg = {"vision": {"enabled": False}}
        runner.set_vision_app(cfg, "park_waits")
        self.assertNotIn("app", cfg["vision"])

    def test_visual_oracles_are_told_apart(self):
        self.assertTrue(runner.is_visual_oracle(Path("tests/hidden/visual/ui.test.js")))
        self.assertFalse(runner.is_visual_oracle(Path("tests/hidden/ui.test.js")))
        self.assertFalse(runner.is_visual_oracle(Path("tests/ui.test.js")))
        self.assertFalse(runner.is_visual_oracle(Path("tests/visual/ui.test.js")))

    def test_metrics_of_a_run_the_gate_sent_back_once(self):
        self.write("config.json", {"vision": {"enabled": True, "app": "park_waits"}})
        self.write("usage.json", [
            {"role": "agent", "model": "m", "calls": 20, "input_tokens": 1000, "output_tokens": 100,
             "total_tokens": 1100, "cost_usd": 0.5, "turns": 20, "terminated": True},
            {"role": "vision", "model": "m", "calls": 5, "input_tokens": 400, "output_tokens": 50,
             "total_tokens": 450, "cost_usd": 0.04, "checks": 2, "rounds": 1}])
        self.write("vision.json", {"gate_fired": True, "checks": 2, "rounds": 1, "errors": 0, "issues_first": 2,
                                   "issues_last": 0, "first_verdict": "fail", "final_verdict": "pass",
                                   "usage": {"cost_usd": 0.04}})
        m = runner.collect_metrics(self.dir)
        self.assertEqual((m["llm_calls"], m["total_tokens"], m["cost_usd"]), (25, 1550, 0.54))   # critic included
        self.assertEqual((m["turns"], m["hit_turn_limit"]), (20, 0))
        self.assertEqual((m["gate_fired"], m["vision_rounds"], m["vision_issues"], m["vision_verdict"],
                          m["vision_cost_usd"]), (1, 1, 2, "pass", 0.04))

    def test_metrics_when_the_turn_limit_ended_the_run(self):
        self.write("config.json", {"vision": {"enabled": True}})
        self.write("usage.json", [{"role": "agent", "model": "m", "calls": 60, "input_tokens": 9, "output_tokens": 1,
                                   "total_tokens": 10, "cost_usd": 0.1, "turns": 60, "terminated": False}])
        m = runner.collect_metrics(self.dir)
        self.assertEqual((m["gate_fired"], m["vision_rounds"], m["vision_issues"], m["vision_verdict"],
                          m["vision_cost_usd"], m["hit_turn_limit"]), (0, 0, 0, "", 0.0, 1))

    def test_metrics_when_the_review_could_not_run(self):
        self.write("config.json", {"vision": {"enabled": True}})
        self.write("vision.json", {"gate_fired": True, "checks": 1, "rounds": 0, "errors": 1, "issues_first": 0,
                                   "final_verdict": "", "usage": {}})
        m = runner.collect_metrics(self.dir)
        self.assertEqual((m["gate_fired"], m["vision_verdict"], m["vision_cost_usd"]), (1, "error", 0.0))

    def test_a_run_stopped_by_the_daily_quota_is_recognised(self):
        self.assertFalse(runner.hit_daily_quota(self.dir))                    # no log at all
        (self.dir / ".waa" / "runner_stdout.log").write_text(
            "RuntimeError: Bedrock API error: An error occurred (ThrottlingException) when calling the Converse "
            "operation (reached max retries: 4): Too many tokens per day, please wait before trying again.")
        self.assertTrue(runner.hit_daily_quota(self.dir))
        (self.dir / ".waa" / "runner_stdout.log").write_text("Traceback ... KeyError: 'x'")
        self.assertFalse(runner.hit_daily_quota(self.dir))

    def test_vision_columns_stay_blank_without_the_gate(self):
        for cfg in ({}, {"vision": {"enabled": False}}, {"vision": {"enabled": True}, "team": {"enabled": True}}):
            self.write("config.json", cfg)
            m = runner.collect_metrics(self.dir)
            self.assertEqual([m[c] for c in VISION_COLUMNS[4:]], ["", "", "", "", ""], cfg)


class TestDryRunWithVision(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="exp_vision_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pipeline(self):
        args = [sys.executable, str(ROOT / "experiments" / "run_experiments.py"),
                "--targets", "chat_room", "--settings", "baseline_haiku", "vision_haiku", "--repeats", "1",
                "--dry-run", "--runs-dir", str(self.tmp / "runs"), "--results-dir", str(self.tmp / "results")]
        out = subprocess.run(args, capture_output=True, text=True, timeout=600)
        self.assertEqual(out.returncode, 0, out.stderr)

        rows = {r["setting"]: r for r in load(self.tmp / "results" / "results.csv")}
        self.assertEqual(set(rows), {"baseline_haiku", "vision_haiku"})
        for column in VISION_COLUMNS:
            self.assertIn(column, rows["vision_haiku"])
        # the scripted dry-run agent never says <terminate>, so the gate is on but never fires
        vision, base = rows["vision_haiku"], rows["baseline_haiku"]
        self.assertEqual((vision["gate_fired"], vision["vision_rounds"], vision["hit_turn_limit"]), ("0", "0", "1"))
        self.assertEqual((base["gate_fired"], base["vision_rounds"], base["hit_turn_limit"]), ("", "", "1"))
        cfg = json.loads((self.tmp / "runs" / "chat_room__vision_haiku__r1" / ".waa" / "config.json").read_text())
        self.assertTrue(cfg["vision"]["enabled"])
        self.assertEqual(cfg["vision"]["app"], "chat_room")     # a build task gets its own views
        base_cfg = json.loads((self.tmp / "runs" / "chat_room__baseline_haiku__r1" / ".waa" / "config.json").read_text())
        self.assertNotIn("app", base_cfg.get("vision", {}))
        self.assertFalse((self.tmp / "runs" / "chat_room__vision_haiku__r1" / ".waa" / "shots").exists())


if __name__ == "__main__":
    unittest.main()
