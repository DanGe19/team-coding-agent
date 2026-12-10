"""
Vision, part 2: screenshots and the layout probe.

The pure-Python parts (tiling, grouping of findings, view lookup) always run. The browser part
starts a tiny Node app (no npm install) on a free port and needs `node` plus Playwright's Chromium;
it is skipped when either is missing. It never touches port 3000 and never stops other servers.
"""
import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.vision import Capture, Shot, VisionError, _tile_ranges, capture, load_views
from waa.vision_probe import format_findings, summarize

ROOT = Path(__file__).resolve().parent.parent

INDEX_JS = r"""
const http = require('http');
let note = '';
const page = (body, extra) => `<!doctype html><html><head><meta charset="utf-8"><style>
  body { margin: 0; font-family: sans-serif; color: #111; background: #fff; }
  nav { display: flex; gap: 8px; padding: 12px; }
  .tab { padding: 8px 16px; border: 1px solid #888; background: #eee; color: #111; }
  h1 { margin: 12px; }
  .panel { margin: 12px; padding: 12px; border: 1px solid #ccc; background: #fafafa; }
  ${extra || ''}
</style></head><body>${body}</body></html>`;
const NAV = '<nav><button class="tab" id="tab-a">Standings</button><button class="tab" id="tab-b">Players</button>' +
            '<button class="tab" id="tab-c">Injuries</button></nav>';
http.createServer((req, res) => {
  const url = req.url.split('?')[0];
  if (req.method === 'POST' && url === '/api/note') {
    let data = '';
    req.on('data', c => data += c);
    req.on('end', () => { note = JSON.parse(data || '{}').text || ''; res.end('{"ok":true}'); });
    return;
  }
  res.setHeader('Content-Type', 'text/html');
  if (url === '/') {
    res.end(page(NAV + '<h1>Demo</h1><div class="panel" id="note">' + (note || 'empty') + '</div>' +
      '<div class="panel" id="detail" hidden>Detail is open</div>' +
      '<script>document.getElementById("tab-b").onclick = () => { document.getElementById("detail").hidden = false; };</script>'));
  } else if (url === '/broken') {
    res.end(page(NAV + '<h1>Demo with a rather long heading</h1><div class="panel">Text</div>' +
      '<script>undefinedFunction();</script>',
      '.tab { margin-left: -40px; } h1 { height: 9px; overflow: hidden; } .panel { color: #fbfbfb; }'));
  } else if (url === '/tall') {
    res.end(page('<h1>Tall</h1><div class="panel" style="height: 2500px">Long</div>'));
  } else {
    res.statusCode = 404;
    res.end('not found');
  }
}).listen(3000);
"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def browser_available() -> bool:
    if shutil.which("node") is None:
        return False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            return Path(pw.chromium.executable_path).exists()
    except Exception:
        return False


class TestPureParts(unittest.TestCase):
    def test_tile_ranges(self):
        self.assertEqual(_tile_ranges(500, 800, 3), [[0, 500]])
        self.assertEqual(_tile_ranges(800, 800, 3), [[0, 800]])
        self.assertEqual(_tile_ranges(1500, 800, 3), [[0, 800], [800, 700]])
        self.assertEqual(_tile_ranges(1640, 800, 3), [[0, 800], [800, 840]])       # a 40px sliver joins the tile above
        self.assertEqual(_tile_ranges(4047, 800, 3), [[0, 800], [800, 800], [1600, 800]])

    def test_findings_are_grouped_and_formatted(self):
        raw = [{"kind": "overlap", "view": "map", "width": 1280, "sig": "div.marker", "osig": "div.marker",
                "selector": f"#m{i}", "other": f"#m{i + 1}", "text": "", "tile": 1,
                "detail": f"overlaps #m{i + 1} by 20x20px"} for i in range(5)]
        raw.append({"kind": "clipped", "view": "board", "width": 800, "sig": "h2", "osig": "", "selector": "h2",
                    "text": "Mystic Point", "tile": 2, "detail": "text is cut off: 80px of 140px shown"})
        groups = summarize(raw)
        self.assertEqual([(g["kind"], g["view"], g["count"]) for g in groups],
                         [("clipped", "board", 1), ("overlap", "map", 5)])
        self.assertEqual(len(groups[1]["details"]), 2)
        text = format_findings(groups)
        self.assertEqual(len(text.splitlines()), 2)
        self.assertIn('- [clipped] board 800px tile 2: h2 "Mystic Point": text is cut off', text)
        self.assertIn("(and 3 more like this)", text)
        self.assertEqual(format_findings([]), "")

    def test_views_file_covers_every_benchmark_app(self):
        views_file = ROOT / "experiments" / "vision_views.json"
        data = json.loads(views_file.read_text())
        for app in ("park_waits", "kanban", "nba_standings", "pixel_board", "room_booking", "chat_room",
                    "tetris", "snake"):
            views = load_views(views_file, app)
            self.assertTrue(views, app)
            self.assertTrue((ROOT / data[app]["spec"]).exists(), app)
            for view in views:
                self.assertTrue(view["name"] and view["widths"] and view["seeded"], f"{app}/{view.get('name')}")
        with self.assertRaises(KeyError):
            load_views(views_file, "no_such_app")

    def test_capture_round_trips_through_json(self):
        shot = Shot(view="home", width=1280, tile=1, tiles=1, path="/tmp/x.png", url="http://localhost:3000/",
                    viewport={"width": 1280, "height": 800}, y=0, height=800, page_height=800)
        cap = Capture(shots=[shot], findings=[{"kind": "overlap", "view": "home", "width": 1280, "count": 1,
                                               "selector": "a", "other": "b", "text": "", "tile": 1,
                                               "details": ["x"]}],
                      problems=["home: setup failed"], views=[{"name": "home"}])
        again = Capture.from_json(json.loads(json.dumps(cap.to_json())))
        self.assertEqual(again.shots, [shot])
        self.assertEqual(again.findings_text(), cap.findings_text())
        self.assertEqual(again.problems, ["home: setup failed"])


@unittest.skipUnless(browser_available(), "needs node and Playwright's Chromium")
class TestCaptureInBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="test_vision_capture_"))
        cls.app = cls.dir / "app"
        cls.app.mkdir()
        (cls.app / "index.js").write_text(INDEX_JS)
        cls.port = free_port()
        views = [
            {"name": "clean", "path": "/", "widths": [1280, 800], "seeded": "A note that says hello.",
             "setup": [{"method": "POST", "path": "/api/note", "json": {"text": "hello from setup"}}],
             "actions": [{"click": "#tab-b"}]},
            {"name": "broken", "path": "/broken", "widths": [1280]},
            {"name": "tall", "path": "/tall", "widths": [1280]},
            {"name": "gone", "path": "/", "widths": [1280], "actions": [{"click": "#does-not-exist"}]},
        ]
        cls.cap = capture(cls.app, views, cls.dir / "shots", port=cls.port, prefix="r1_", stop_running=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def kinds(self, view):
        return sorted({f["kind"] for f in self.cap.findings if f["view"] == view})

    def test_screenshots_are_written_per_view_width_and_tile(self):
        names = sorted(Path(s.path).name for s in self.cap.shots)
        for expected in ("r1_clean_1280_1.png", "r1_clean_800_1.png", "r1_broken_1280_1.png",
                         "r1_tall_1280_1.png", "r1_tall_1280_3.png"):
            self.assertIn(expected, names)
        for s in self.cap.shots:
            data = Path(s.path).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertGreater(len(data), 1000)
            self.assertTrue(s.url.startswith(f"http://localhost:{self.port}/"))
        tall = [s for s in self.cap.shots if s.view == "tall"]
        self.assertEqual([(s.tile, s.tiles, s.y) for s in tall], [(1, 3, 0), (2, 3, 800), (3, 3, 1600)])
        self.assertGreater(tall[0].page_height, 2500)

    def test_clean_page_has_no_findings(self):
        self.assertEqual(self.kinds("clean"), [])
        self.assertEqual(self.kinds("tall"), [])

    def test_setup_and_actions_ran_before_the_shot(self):
        # the POST in "setup" and the click in "actions" both changed the page; the probe saw the result
        self.assertEqual([p for p in self.cap.problems if p.startswith("clean")], [])
        clean = [v for v in self.cap.views if v["name"] == "clean"][0]
        self.assertEqual(clean["seeded"], "A note that says hello.")
        self.assertEqual(clean["widths"], [1280, 800])

    def test_broken_page_is_measured(self):
        kinds = self.kinds("broken")
        for expected in ("overlap", "clipped", "low-contrast", "page-error"):
            self.assertIn(expected, kinds)
        text = self.cap.findings_text()
        self.assertIn("[overlap] broken 1280px", text)
        self.assertIn("undefinedFunction", text)

    def test_a_failing_action_is_reported_not_fatal(self):
        self.assertTrue(any(p.startswith("gone") for p in self.cap.problems), self.cap.problems)

    def test_no_app_raises(self):
        empty = self.dir / "empty"
        empty.mkdir(exist_ok=True)
        with self.assertRaises(VisionError):
            capture(empty, None, self.dir / "none", port=free_port(), stop_running=False)


if __name__ == "__main__":
    unittest.main()
