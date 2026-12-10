"""
Vision, part 4: the gate before <terminate>, with scripted models and no browser.

Scenario of the main test (the agent and the critic each have their own MockLanguageModel):

  agent   reads public/style.css, then says <terminate>
  gate    check 1: screenshots (faked), critic asks / looks / judges -> one high issue -> REJECT
  agent   gets the issue as a user message, fixes the CSS with fs.edit, says <terminate> again
  gate    check 2: critic looks / judges -> pass -> the run ends

The capture is replaced by a fake that "measures" the overlap while the bad CSS rule is in the
file, so the test needs neither Node nor Chromium. tests/test_vision_capture.py covers the real one.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.agent import Agent
from waa.events import EventLog
from waa.history import UserInstruction
from waa.vision import Capture, Shot, VisionError
from waa.vision_gate import VisionGate, critic_spec, feedback_message, resolve_views
from tests.test_vision_llm import tiny_png

BAD_RULE = "nav .tab { margin-left: -38px; }"
STYLE = "body { font-family: sans-serif; }\n" + BAD_RULE + "\n"
VIEWS = [{"name": "home", "path": "/", "widths": [1280, 800], "seeded": "Three tabs at the top."}]

AGENT_SCRIPT = [
    '<tool_call>{"tool": "fs.read", "arguments": {"path": "public/style.css"}}</tool_call>',
    "Looks finished.\n<terminate>",
    '<tool_call>{"tool": "fs.edit", "arguments": {"path": "public/style.css", '
    '"old_text": "margin-left: -38px;", "new_text": "margin-left: 0;"}}</tool_call>',
    "Fixed the overlap.\n<terminate>",
]

QUESTIONS = '["What is shown in the navigation bar at the top, from left to right?"]'
NOTES_BAD = "LAYOUT: a navigation bar with three buttons drawn on top of each other.\nPROBLEMS: the tab captions overlap."
NOTES_GOOD = "LAYOUT: a navigation bar with three buttons side by side.\nPROBLEMS: none seen."
VERDICT_FAIL = json.dumps({
    "checks": [{"requirement": "three tabs in the navigation bar", "met": "no", "evidence": "tab captions overlap"}],
    "issues": [{"severity": "high", "selector": "nav .tab", "what": "The three tab buttons overlap each other.",
                "how_to_fix": "Remove the negative margin-left on nav .tab."},
               {"severity": "low", "selector": "body", "what": "Plain font.", "how_to_fix": ""}],
    "verdict": "fail"})
VERDICT_PASS = '{"checks": [], "issues": [], "verdict": "pass"}'
CRITIC_SCRIPT = [QUESTIONS, NOTES_BAD, VERDICT_FAIL, NOTES_GOOD, VERDICT_PASS]


def fake_capture(app_dir, views, out_dir, *, port=3000, prefix="", **_):
    """Stands in for waa.vision.capture: one 1x1 image per view and width, and an overlap finding
    for as long as the bad rule is in public/style.css."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    broken = "margin-left: -38px" in (Path(app_dir) / "public" / "style.css").read_text()
    cap = Capture()
    for view in views:
        cap.views.append({"name": view["name"], "path": view.get("path", "/"), "seeded": view.get("seeded", ""),
                          "widths": view["widths"], "pages": []})
        for width in view["widths"]:
            path = out_dir / f"{prefix}{view['name']}_{width}_1.png"
            tiny_png(path)
            cap.shots.append(Shot(view=view["name"], width=width, tile=1, tiles=1, path=str(path),
                                  url=f"http://localhost:{port}/", viewport={"width": width, "height": 800},
                                  y=0, height=800, page_height=800))
            if broken:
                cap.findings.append({"kind": "overlap", "view": view["name"], "width": width, "count": 2,
                                     "selector": "#tab-a", "other": "#tab-b", "text": "Standings", "tile": 1,
                                     "details": ["overlaps #tab-b by 38x34px"]})
    return cap


class GateTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_gate_"))
        (self.dir / ".waa").mkdir()
        (self.dir / "public").mkdir()
        (self.dir / "public" / "style.css").write_text(STYLE)
        (self.dir / "index.js").write_text("// placeholder: the capture is faked in this test\n")
        (self.dir / ".waa" / "instruction.md").write_text(
            "# Bug fix: demo\n\n## Bug report\n\nSomething looks wrong.\n\n---\n\n"
            "# Original specification\n\n# Demo app\n\nThe navigation bar shows three tabs side by side.\n")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write_config(self, agent_script=None, critic_script=None, **vision):
        settings = {"enabled": True, "views": VIEWS, "mock_responses": critic_script or CRITIC_SCRIPT}
        settings.update(vision)
        config = {"llm_type": "mock", "max_turns": 10, "mock_responses": agent_script or AGENT_SCRIPT,
                  "vision": settings}
        (self.dir / ".waa" / "config.json").write_text(json.dumps(config))
        return config

    def run_agent(self, capture=fake_capture, **agent_kwargs):
        agent = Agent(self.dir, **agent_kwargs)
        with mock.patch("waa.vision_gate.capture", side_effect=capture) as patched:
            agent.run()
        return agent, patched

    def events(self, *types):
        return EventLog.read(self.dir, types=list(types))


class TestRejectFixApprove(GateTestCase):
    def test_reject_fix_approve(self):
        self.write_config()
        agent, patched = self.run_agent()

        # the agent was sent back once, fixed the file, and the second review let it end
        self.assertEqual(patched.call_count, 2)
        self.assertNotIn("-38px", (self.dir / "public" / "style.css").read_text())
        self.assertEqual(agent.llm.call_count, 4)
        self.assertEqual(agent.vision.rejections, 1)
        self.assertEqual([c["verdict"] for c in agent.vision.checks], ["fail", "pass"])
        self.assertEqual([c["rejected"] for c in agent.vision.checks], [True, False])

        # the issue reached the agent as a user message; the bug report did not reach the critic
        feedback = [h.get_content() for h in agent.history if isinstance(h, UserInstruction)][1]
        self.assertIn("VISUAL REVIEW", feedback)
        self.assertIn("round 1 of 2", feedback)
        self.assertIn("The three tab buttons overlap each other.", feedback)
        self.assertIn("Remove the negative margin-left", feedback)
        self.assertIn("[overlap]", feedback)               # the measurement is passed on
        self.assertNotIn("Plain font", feedback)           # low issues are not
        self.assertNotIn("<terminate>", feedback)

        # the critic: 3 calls for check 1 (ask, look, judge), 2 for check 2 (questions are reused)
        critic = agent.vision.llm
        self.assertIsNot(critic, agent.llm)
        self.assertEqual(critic.call_count, 5)
        self.assertEqual(critic.images_received, 4)        # 2 widths x 2 checks, in the two look calls

        # events
        checks = self.events("visual_check")
        self.assertEqual([e["data"]["verdict"] for e in checks], ["fail", "pass"])
        self.assertEqual([e["data"]["rejected"] for e in checks], [True, False])
        self.assertEqual(checks[0]["data"]["issues"][0]["view"], "home")
        self.assertGreater(checks[0]["data"]["usage"]["calls"], 0)
        shots = self.events("screenshot")
        self.assertEqual([e["data"]["path"] for e in shots],
                         [".waa/shots/r1_home_1280_1.png", ".waa/shots/r1_home_800_1.png",
                          ".waa/shots/r2_home_1280_1.png", ".waa/shots/r2_home_800_1.png"])
        for e in shots:
            self.assertTrue((self.dir / e["data"]["path"]).exists())
        end = self.events("run_end")[0]["data"]
        self.assertTrue(end["terminated"])
        self.assertEqual(end["turns"], 4)

        # usage: the critic has its own entry, after the agent's
        usage = json.loads((self.dir / ".waa" / "usage.json").read_text())
        self.assertEqual([u["role"] for u in usage], ["agent", "vision"])
        self.assertEqual(usage[1]["calls"], 5)
        self.assertEqual(usage[1]["rounds"], 1)

        # summary for the experiment runner
        summary = json.loads((self.dir / ".waa" / "vision.json").read_text())
        self.assertTrue(summary["gate_fired"])
        self.assertEqual((summary["checks"], summary["rounds"], summary["errors"]), (2, 1, 0))
        self.assertEqual((summary["issues_first"], summary["issues_last"]), (1, 0))
        self.assertEqual((summary["first_verdict"], summary["final_verdict"]), ("fail", "pass"))

    def test_critic_gets_the_specification_without_the_bug_report(self):
        self.write_config()
        seen = []
        real = VisionGate._review

        def spy(gate, n, turns_left, record):
            out = real(gate, n, turns_left, record)
            seen.append(gate.llm)
            return out

        with mock.patch.object(VisionGate, "_review", spy):
            self.run_agent()
        spec = critic_spec((self.dir / ".waa" / "instruction.md").read_text())
        self.assertTrue(spec.startswith("# Demo app"))
        self.assertNotIn("Bug report", spec)
        self.assertEqual(critic_spec("# Plain task\n\nBuild it."), "# Plain task\n\nBuild it.")


class TestLimits(GateTestCase):
    def test_rounds_run_out(self):
        """The critic never approves: with max_rounds 1 the agent is sent back once, then the run ends."""
        agent_script = [AGENT_SCRIPT[1]]                                # terminate again and again
        critic_script = [QUESTIONS, NOTES_BAD, VERDICT_FAIL, NOTES_BAD, VERDICT_FAIL]
        self.write_config(agent_script, critic_script, max_rounds=1)
        agent, patched = self.run_agent()
        self.assertEqual(patched.call_count, 2)
        self.assertEqual(agent.llm.call_count, 2)
        self.assertEqual([c["rejected"] for c in agent.vision.checks], [True, False])
        self.assertEqual([c["verdict"] for c in agent.vision.checks], ["fail", "fail"])
        self.assertTrue(self.events("run_end")[0]["data"]["terminated"])
        summary = json.loads((self.dir / ".waa" / "vision.json").read_text())
        self.assertEqual((summary["rounds"], summary["final_verdict"], summary["issues_last"]), (1, "fail", 1))

    def test_no_turn_left_means_no_rejection(self):
        config = self.write_config([AGENT_SCRIPT[1]])
        config["max_turns"] = 1
        (self.dir / ".waa" / "config.json").write_text(json.dumps(config))
        agent, patched = self.run_agent()
        self.assertEqual(patched.call_count, 1)
        self.assertEqual(agent.vision.checks[0]["verdict"], "fail")
        self.assertFalse(agent.vision.checks[0]["rejected"])
        self.assertTrue(self.events("run_end")[0]["data"]["terminated"])

    def test_gate_never_fires_when_the_agent_never_terminates(self):
        config = self.write_config([AGENT_SCRIPT[0]])
        config["max_turns"] = 3
        (self.dir / ".waa" / "config.json").write_text(json.dumps(config))
        agent, patched = self.run_agent()
        patched.assert_not_called()
        self.assertIsNone(agent.vision)
        self.assertFalse((self.dir / ".waa" / "vision.json").exists())
        self.assertEqual([u["role"] for u in json.loads((self.dir / ".waa" / "usage.json").read_text())], ["agent"])

    def test_probe_mode_uses_measurements_only(self):
        """mode "probe": no image is sent, and a view without measurements costs no call at all."""
        critic_script = [VERDICT_FAIL]                                  # check 1: one judge call; check 2: none
        self.write_config(critic_script=critic_script, mode="probe")
        agent, patched = self.run_agent()
        self.assertEqual(patched.call_count, 2)
        self.assertEqual(agent.vision.llm.call_count, 1)
        self.assertEqual(agent.vision.llm.images_received, 0)
        self.assertEqual([c["verdict"] for c in agent.vision.checks], ["fail", "pass"])
        self.assertNotIn("-38px", (self.dir / "public" / "style.css").read_text())


class TestFailOpen(GateTestCase):
    def test_capture_failure_ends_the_run_normally(self):
        self.write_config()

        def broken_capture(*args, **kwargs):
            raise VisionError("could not start Chromium: not installed")

        agent, patched = self.run_agent(capture=broken_capture)
        self.assertEqual(patched.call_count, 1)
        self.assertEqual(agent.llm.call_count, 2)                       # read, terminate: no extra turn
        check = self.events("visual_check")[0]["data"]
        self.assertEqual(check["verdict"], "error")
        self.assertIn("Chromium", check["error"])
        self.assertFalse(check["rejected"])
        self.assertTrue(self.events("run_end")[0]["data"]["terminated"])
        self.assertEqual([u["role"] for u in json.loads((self.dir / ".waa" / "usage.json").read_text())], ["agent"])
        summary = json.loads((self.dir / ".waa" / "vision.json").read_text())
        self.assertEqual((summary["checks"], summary["errors"], summary["final_verdict"]), (1, 1, ""))

    def test_unusable_review_ends_the_run_normally(self):
        critic_script = [QUESTIONS, NOTES_BAD, "I think it looks fine.", "Still not JSON."]
        self.write_config(critic_script=critic_script)
        agent, _ = self.run_agent()
        self.assertEqual(agent.llm.call_count, 2)
        self.assertEqual(agent.vision.checks[0]["verdict"], "error")
        self.assertEqual(agent.vision.rejections, 0)

    def test_missing_index_js_is_not_reviewed(self):
        self.write_config()
        (self.dir / "index.js").unlink()
        agent, patched = self.run_agent()
        patched.assert_not_called()
        self.assertIn("index.js", agent.vision.checks[0]["error"])
        self.assertTrue(self.events("run_end")[0]["data"]["terminated"])


class TestSwitches(GateTestCase):
    def test_disabled_gate_changes_nothing(self):
        self.write_config(enabled=False)
        agent, patched = self.run_agent()
        patched.assert_not_called()
        self.assertIsNone(agent.vision)
        self.assertEqual(agent.llm.call_count, 2)                       # first <terminate> is accepted
        self.assertIn("-38px", (self.dir / "public" / "style.css").read_text())
        self.assertEqual(self.events("visual_check", "screenshot"), [])
        self.assertFalse((self.dir / ".waa" / "shots").exists())

    def test_team_roles_do_not_use_the_gate(self):
        self.write_config()
        agent, patched = self.run_agent(role="coder", log_name="coder_t1_r1")
        patched.assert_not_called()
        self.assertIsNone(agent.vision)


class TestHelpers(unittest.TestCase):
    def test_resolve_views(self):
        work = Path(tempfile.mkdtemp(prefix="test_vision_views_"))
        try:
            self.assertEqual(resolve_views({"views": VIEWS}, work), VIEWS)
            self.assertEqual(resolve_views({}, work)[0]["path"], "/")
            park = resolve_views({"app": "park_waits"}, work)             # the repo's experiments/vision_views.json
            self.assertEqual([v["name"] for v in park], ["board", "map"])
            (work / "views.json").write_text(json.dumps({"demo": {"views": VIEWS}}))
            self.assertEqual(resolve_views({"app": "demo", "views_file": "views.json"}, work), VIEWS)
            with self.assertRaises(KeyError):
                resolve_views({"app": "nope"}, work)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def test_feedback_message_ranks_and_limits_issues(self):
        issues = [{"severity": "medium", "view": "a", "what": "medium one", "selector": "", "how_to_fix": ""}]
        issues += [{"severity": "high", "view": "a", "what": f"high {i}", "selector": "#x", "how_to_fix": "fix"}
                   for i in range(9)]
        text = feedback_message(issues, "", 2, 2)
        self.assertIn("round 2 of 2", text)
        self.assertLess(text.index("high 0"), text.index("high 7"))
        self.assertNotIn("high 8", text)                                 # 8 at most
        self.assertNotIn("medium one", text)
        self.assertNotIn("Measured in the page", text)

    def test_unknown_mode_is_refused(self):
        with self.assertRaises(ValueError):
            VisionGate(Path("."), {"vision": {"enabled": True, "mode": "guess"}})


if __name__ == "__main__":
    unittest.main()
