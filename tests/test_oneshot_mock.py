"""One-shot mode: a single mock response is split into files; unsafe paths are ignored; usage is recorded."""
import json, shutil, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from waa.oneshot import OneShotRunner

RESP = '<file path="package.json">\n{"name":"x","version":"1.0.0"}\n</file>\n<file path="public/index.html">\n<h1>hi</h1>\n</file>\n<file path="../evil.txt">no</file>\n<file path=".waa/config.json">{}</file>'

class TestOneShot(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_oneshot_"))
        (self.dir / ".waa").mkdir()
        (self.dir / ".waa" / "config.json").write_text(json.dumps({"llm_type": "mock", "mode": "oneshot", "mock_responses": [RESP]}))
        (self.dir / ".waa" / "instruction.md").write_text("Build hi.")
    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
    def test_writes_files_and_usage(self):
        s = OneShotRunner(self.dir).run()
        self.assertEqual(sorted(s["files"]), ["package.json", "public/index.html"])
        self.assertEqual((self.dir / "public" / "index.html").read_text().strip(), "<h1>hi</h1>")
        self.assertFalse((self.dir.parent / "evil.txt").exists())
        usage = json.loads((self.dir / ".waa" / "usage.json").read_text())
        self.assertEqual(usage[0]["role"], "oneshot"); self.assertEqual(usage[0]["calls"], 1)
        events = [json.loads(l)["type"] for l in (self.dir / ".waa" / "events.jsonl").read_text().splitlines()]
        self.assertEqual(events[0], "run_start"); self.assertEqual(events[-1], "run_end")

if __name__ == "__main__":
    unittest.main()
