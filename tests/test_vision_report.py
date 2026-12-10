"""Vision, reporting: the results table and the before/after gallery, on a tiny made-up experiment
(no model calls, no servers, no browsers)."""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT / "experiments" / "tools"))
import make_gallery  # noqa: E402
import run_experiments as runner  # noqa: E402
import vision_table  # noqa: E402


def row(target, setting, repeat, **kw):
    r = {k: "" for k in runner.CSV_FIELDS}
    r.update(run_name=f"{target}__{setting}__r{repeat}", target=target, setting=setting, repeat=repeat,
             status="done", llm_calls=10, models="haiku-4-5", total_tokens=1000000, cost_usd=1.0,
             hidden_passed=10, hidden_failed=0, turns=20, hit_turn_limit=0)
    r.update(kw)
    return r


class TestVisionTable(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_report_"))
        rows = [
            row("vbug_01_x", "baseline_haiku", 1, visual_passed=1, visual_failed=1),
            row("vbug_01_x", "baseline_haiku", 2, visual_passed=2, visual_failed=0),
            row("vbug_01_x", "vision_haiku", 1, visual_passed=2, visual_failed=0, gate_fired=1, vision_rounds=1,
                vision_verdict="pass", vision_cost_usd=0.05, total_tokens=2000000, cost_usd=2.0,
                cache_read_tokens=1500000, billed_cost_usd=0.5),
            row("vbug_01_x", "vision_haiku", 2, visual_passed=2, visual_failed=0, gate_fired=1, vision_rounds=0,
                vision_verdict="pass", vision_cost_usd=0.03),
            row("shop", "baseline_haiku", 1, hidden_passed=0, hidden_failed=7),
            row("shop", "vision_haiku", 1, hidden_passed=8, hidden_failed=2, gate_fired=0, vision_rounds=0,
                turns=60, hit_turn_limit=1),
            dict(row("shop", "vision_haiku", 2), status="failed", llm_calls=0),         # never counted
        ]
        self.csv = self.dir / "results.csv"
        with open(self.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=runner.CSV_FIELDS)
            w.writeheader()
            w.writerows(rows)
        self.runs = self.dir / "runs"
        (self.runs / "shop__baseline_haiku__r1").mkdir(parents=True)                  # a run folder without index.js
        (self.runs / "shop__vision_haiku__r1").mkdir()
        (self.runs / "shop__vision_haiku__r1" / "index.js").write_text("// app")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_table(self):
        text = vision_table.Table(vision_table.load(self.csv), self.runs).markdown("T", "results.csv")
        self.assertIn("6 runs on 2 tasks", text)
        # the bug is fixed only when every visual check passes
        self.assertIn("| vbug_01_x | 1 of 2 | 2 of 2 | 1.00M | 1.50M | $1.00 | $1.50 | 1, 0 | pass, pass |", text)
        self.assertIn("| **All 1** | **1 of 2** | **2 of 2** |", text)
        # build tasks: a run without an app and a run that hit the turn limit are marked
        self.assertIn("| shop | baseline | 0/7† | 1.00M | $1.00 | 20 | - | - |", text)
        self.assertIn("| shop | vision | 8/2 | 1.00M | $1.00 | 60* | 0 | - |", text)
        self.assertIn("the agent produced no app", text)
        self.assertIn("ended at the turn limit", text)
        self.assertIn("Vision runs: 3. The gate reviewed 2 of them", text)
        self.assertIn("It sent the agent back at least once in 1 runs (1 send-backs in all)", text)
        # cost: list price for all runs, the cache discount only where the cache was used
        self.assertIn("6 runs, 7.00M tokens, $7.00 at list price (baseline $3.00, vision $4.00)", text)
        self.assertIn("1 runs used the prompt cache", text)
        self.assertIn("Billed for all 6 runs: $5.50", text)

    def test_functional_bugs_and_tasks_without_hidden_tests(self):
        rows = [
            row("bugfix_x", "baseline_haiku", 1, hidden_passed=9, hidden_failed=1),
            row("bugfix_x", "vision_haiku", 1, gate_fired=1, vision_rounds=0, vision_verdict="pass"),
            row("game", "baseline_haiku", 1, hidden_passed=0, hidden_failed=0, visible_passed=5, visible_failed=1),
            row("game", "vision_haiku", 1, hidden_passed=0, hidden_failed=0, visible_passed=6, visible_failed=0,
                gate_fired=1, vision_rounds=1, vision_verdict="pass"),
        ]
        rows = [{k: str(v) for k, v in r.items()} for r in rows]          # as the csv reader hands them over
        text = vision_table.Table(rows, self.runs).markdown("T", "results.csv")
        # a functional bug is fixed when every hidden test passes; it is not listed with the build tasks
        self.assertIn("## Functional-bug tasks", text)
        self.assertIn("| bugfix_x | 0 of 1 | 1 of 1 | 1.00M | 1.00M | $1.00 | $1.00 | 0 | pass |", text)
        self.assertIn("| bugfix_x | 9/1 | 10/0 |", text)
        self.assertNotIn("| bugfix_x | baseline |", text)
        self.assertNotIn("## Visual-bug tasks", text)
        # a build task without hidden tests shows its visible tests, marked
        self.assertIn("| game | baseline | 5/1\u2021 | 1.00M | $1.00 | 20 | - | - |", text)
        self.assertIn("| game | vision | 6/0\u2021 | 1.00M | $1.00 | 20 | 1 | pass |", text)
        self.assertIn("the task has no hidden tests", text)

    def test_main_writes_the_file(self):
        out = self.dir / "table.md"
        self.assertEqual(vision_table.main(["--results", str(self.csv), "--runs-dir", str(self.runs),
                                            "--out", str(out)]), 0)
        self.assertTrue(out.read_text().startswith("# Vision loop: baseline against vision"))


class TestGallery(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_gallery_"))
        self.run = self.dir / "runs" / "shop__vision_haiku__r1"
        shots = self.run / ".waa" / "shots"
        shots.mkdir(parents=True)
        events = []
        for check, colour in ((1, "yellow"), (2, "black")):
            for view in ("home", "cart"):
                for tile in (1, 2):
                    img = Image.new("RGB", (800, 400), "white")
                    if view == "home" and tile == 1:              # only the home page changes between reviews
                        ImageDraw.Draw(img).rectangle([100, 100, 300, 160], fill=colour)
                    name = f".waa/shots/r{check}_{view}_800_{tile}.png"
                    img.save(self.run / name)
                    events.append({"type": "screenshot", "data": {"path": name, "view": view, "width": 800,
                                                                  "tile": tile, "tiles": 2, "check": check}})
        (self.run / ".waa" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in events))
        (self.run / ".waa" / "vision.json").write_text(json.dumps({"rounds": 1, "history": [
            {"check": 1, "verdict": "fail", "issues": [{"severity": "high", "view": "home", "selector": ".price",
                                                         "what": "yellow text on white <b>"}]},
            {"check": 2, "verdict": "pass", "issues": []}]}))
        self.csv = self.dir / "results.csv"
        with open(self.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=runner.CSV_FIELDS)
            w.writeheader()
            w.writerow(row("shop", "vision_haiku", 1, gate_fired=1, vision_rounds=1, vision_verdict="pass"))
            w.writerow(row("shop", "vision_haiku", 2, gate_fired=1, vision_rounds=0, vision_verdict="pass"))
            w.writerow(row("shop", "baseline_haiku", 1))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_gallery(self):
        out = self.dir / "gallery"
        self.assertEqual(make_gallery.main(["--results", str(self.csv), "--runs-dir", str(self.dir / "runs"),
                                            "--out", str(out)]), 0)
        # one pair: the view the first review complained about; the other view is left out
        self.assertEqual([p.name for p in (out / "img").iterdir()], ["shop__vision_haiku__r1__home_800.jpg"])
        pair = Image.open(out / "img" / "shop__vision_haiku__r1__home_800.jpg")
        self.assertEqual(pair.width, make_gallery.SIDE_W * 2 + make_gallery.GAP)
        self.assertEqual(pair.height, make_gallery.HEAD_H + 640)         # two 800 x 400 tiles, scaled to 640 wide
        page = (out / "index.html").read_text()
        self.assertIn("1 of 2 vision runs were sent back", page)
        self.assertIn("yellow text on white &lt;b&gt;", page)            # text from the model is escaped
        self.assertIn("Nothing: the page passed.", page)
        self.assertIn("img/shop__vision_haiku__r1__home_800.jpg", page)
        self.assertIn("% of the page changed", page)

    def test_changed_share_and_frame(self):
        a = Image.new("RGB", (100, 100), "white")
        b = a.copy()
        self.assertEqual(make_gallery.changed(a, b), (0.0, None))
        ImageDraw.Draw(b).rectangle([10, 10, 19, 19], fill="black")
        share, box = make_gallery.changed(a, b)
        self.assertAlmostEqual(share, 0.01)
        self.assertEqual(box, (10, 10, 20, 20))
        share, box = make_gallery.changed(a, Image.new("RGB", (100, 100), "black"))
        self.assertEqual((share, box), (1.0, None))                      # changed everywhere: no frame


if __name__ == "__main__":
    unittest.main()
