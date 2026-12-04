"""
Mock-LLM tests for reviewer v2 (team.reviewer_version = 2).

  - a verdict with a failing check becomes REJECT and the failing rule reaches the coder
  - a reviewer that runs out of turns is asked once more, with no tools; no verdict => REJECT
  - the reviewer has http.request, the coder does not
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.llm import MockLanguageModel
from waa.team import TeamOrchestrator

PLAN = '''<plan>
[{"id": 1, "title": "Server", "description": "Create app.js.", "acceptance": ["app.js exists"]}]
</plan>
<terminate>'''
CODER = [
    '<tool_call>{"tool": "fs.write", "arguments": {"path": "app.js", "content": "const port = 8080;\\n"}}</tool_call>',
    '<terminate>',
]
APPROVE_WITH_FAIL = '''<verdict>
{"verdict": "APPROVE", "summary": "Looks fine.",
 "checks": [{"rule": "port must be 3000", "method": "fs.read", "result": "fail", "evidence": "port = 8080"},
            {"rule": "app.js exists", "method": "fs.ls", "result": "pass", "evidence": "listed"}],
 "issues": []}
</verdict>
<terminate>'''
APPROVE_OK = '''<verdict>{"verdict": "APPROVE", "summary": "ok",
 "checks": [{"rule": "app.js exists", "method": "fs.ls", "result": "pass", "evidence": "listed"}], "issues": []}</verdict>
<terminate>'''
READ = '<tool_call>{"tool": "fs.read", "arguments": {"path": "app.js"}}</tool_call>'
HTTP = '<tool_call>{"tool": "http.request", "arguments": {"method": "GET", "path": "/"}}</tool_call>'


class TestReviewerV2(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_team_v2_"))
        (self.dir / ".waa").mkdir()
        (self.dir / ".waa" / "config.json").write_text(json.dumps({
            "llm_type": "mock", "max_turns": 10,
            "team": {"enabled": True, "max_review_rounds": 2, "reviewer_version": 2,
                     "planner_max_turns": 2, "coder_max_turns": 6, "reviewer_max_turns": 3},
        }))
        (self.dir / ".waa" / "instruction.md").write_text("Build a demo app on port 3000.")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_failing_check_downgrades_to_reject_and_reaches_coder(self):
        script = [PLAN, *CODER, READ, APPROVE_WITH_FAIL, *CODER, READ, APPROVE_OK]
        summary = TeamOrchestrator(self.dir, llm=MockLanguageModel(responses=script)).run()
        rounds = summary["tasks"][0]["rounds"]
        self.assertEqual([r["verdict"] for r in rounds], ["REJECT", "APPROVE"])
        self.assertEqual(rounds[0]["issues"][0]["where"], "(spec)")
        self.assertIn("port must be 3000", (self.dir / ".waa" / "logs" / "coder_t1_r2.log").read_text())

    def test_no_verdict_is_rejected_after_one_forced_call(self):
        # reviewer_max_turns = 3: three tool calls, then the forced no-tools call also gives nothing.
        script = [PLAN, *CODER, READ, READ, READ, "I am not sure.", *CODER, READ, APPROVE_OK]
        llm = MockLanguageModel(responses=script)
        summary = TeamOrchestrator(self.dir, llm=llm).run()
        rounds = summary["tasks"][0]["rounds"]
        self.assertEqual(rounds[0]["verdict"], "REJECT")
        self.assertEqual(llm.call_count, len(script))
        log = (self.dir / ".waa" / "logs" / "reviewer_t1_r1.log").read_text()
        self.assertIn("no turns left for tools", log)

    def test_forced_call_can_still_produce_verdict(self):
        script = [PLAN, *CODER, READ, READ, READ, APPROVE_OK]
        summary = TeamOrchestrator(self.dir, llm=MockLanguageModel(responses=script)).run()
        self.assertEqual(summary["tasks"][0]["rounds"][0]["verdict"], "APPROVE")

    def test_http_tool_only_for_reviewer(self):
        script = [PLAN, HTTP, '<terminate>', HTTP, APPROVE_OK]
        TeamOrchestrator(self.dir, llm=MockLanguageModel(responses=script)).run()
        coder_log = (self.dir / ".waa" / "logs" / "coder_t1_r1.log").read_text()
        reviewer_log = (self.dir / ".waa" / "logs" / "reviewer_t1_r1.log").read_text()
        self.assertNotIn("http.request", coder_log.split("Registered tools:")[1].split("\n")[0])
        self.assertIn("http.request", reviewer_log.split("Registered tools:")[1].split("\n")[0])
        self.assertIn("is the server running", reviewer_log)  # tool ran, server is down


if __name__ == "__main__":
    unittest.main()
