"""
Vision loop (feature 2): look at the running app instead of guessing the layout from source.

    capture(app_dir, views, out_dir) -> Capture     screenshots + layout probe findings
    waa.vision_critic.critique(capture, spec, llm)  a vision model reviews them: verdict + issues

For every view the harness starts a fresh server (so seeding data cannot disturb the agent's own
state), seeds it through the app's API, opens the page in headless Chromium at each width, runs the
layout probe (waa/vision_probe.py) and saves the full page as viewport-height tiles.

A view (one entry of `vision.views` in .waa/config.json):

    {"name": "map",                      label used in file names and reports
     "path": "/?test=1",                 page to open
     "widths": [1280, 800],              viewport widths, each captured separately
     "setup": [{"method": "POST", "path": "/api/guests", "json": {"count": 300}, "repeat": 1}],
     "actions": [{"click": "#btn-view"}],   after load: click / fill / press / select / wait_for / wait_ms
     "now": "2026-03-02T12:00:00Z",      optional: freeze the page's clock (Date.now) at this time
     "seeded": "300 guests after 20 ticks"} one line telling the critic what data it is looking at

Quick look from a shell (port other than 3000 leaves any running dev server alone):

    python -m waa.vision experiments/reference/park_waits --app park_waits --port 3117 --out /tmp/shots
"""
import argparse
import json
import math
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .vision_probe import MIN_CONTRAST, PROBE_JS, format_findings, summarize

DEFAULT_PORT = 3000
TILE_HEIGHT = 800          # one tile = one screen; a taller image would be downscaled by the API
MAX_TILES = 3
DEFAULT_VIEWS: List[Dict[str, Any]] = [{"name": "home", "path": "/", "widths": [1280]}]

# Jump every animation and transition to its end state so shots and measurements are stable.
FREEZE_CSS = ("*, *::before, *::after { animation-duration: 0s !important; animation-delay: 0s !important; "
              "transition-duration: 0s !important; transition-delay: 0s !important; "
              "scroll-behavior: auto !important; caret-color: transparent !important; }")

# Preloaded into node (NODE_OPTIONS=--require) when a port other than 3000 is asked for:
# the app still calls listen(3000), the call is redirected. The app's files are not touched.
PORT_SHIM_JS = """
const net = require('net');
const want = Number(process.env.WAA_VISION_PORT);
const listen = net.Server.prototype.listen;
net.Server.prototype.listen = function (...args) {
  if (want) {
    if (typeof args[0] === 'number' || (typeof args[0] === 'string' && /^\\d+$/.test(args[0]))) args[0] = want;
    else if (args[0] && typeof args[0] === 'object' && 'port' in args[0]) args[0] = Object.assign({}, args[0], { port: want });
  }
  return listen.apply(this, args);
};
"""


class VisionError(RuntimeError):
    """Capture could not run (no app, server did not start, browser missing)."""


@dataclass
class Shot:
    view: str
    width: int
    tile: int                 # 1-based
    tiles: int
    path: str
    url: str
    viewport: Dict[str, int]
    y: int                    # top of this tile in page coordinates
    height: int
    page_height: int


@dataclass
class Capture:
    shots: List[Shot] = field(default_factory=list)
    findings: List[Dict[str, Any]] = field(default_factory=list)      # grouped, see vision_probe.summarize
    raw_findings: List[Dict[str, Any]] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)                 # setup steps or actions that failed
    views: List[Dict[str, Any]] = field(default_factory=list)         # name, seeded, widths, page sizes

    def findings_text(self) -> str:
        return format_findings(self.findings)

    def to_json(self) -> Dict[str, Any]:
        return {"shots": [asdict(s) for s in self.shots], "findings": self.findings,
                "problems": self.problems, "views": self.views}

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "Capture":
        return cls(shots=[Shot(**s) for s in data.get("shots", [])], findings=data.get("findings", []),
                   problems=data.get("problems", []), views=data.get("views", []))


# ------------------------------------------------------------------ app server

def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def stop_running_servers():
    """Same effect as the agent's npm.stop tool."""
    subprocess.run(["pkill", "-f", "node.*index.js"], capture_output=True)


class AppServer:
    """`node index.js` in app_dir, started fresh and stopped again."""

    def __init__(self, app_dir: Path, port: int = DEFAULT_PORT, log_path: Optional[Path] = None,
                 stop_running: bool = True, startup_timeout: float = 20.0):
        self.app_dir = Path(app_dir)
        self.port = port
        self.log_path = log_path
        self.stop_running = stop_running
        self.startup_timeout = startup_timeout
        self.proc: Optional[subprocess.Popen] = None
        self._log = None
        self._shim: Optional[str] = None

    @property
    def base_url(self) -> str:
        return f"http://localhost:{self.port}"

    def start(self):
        if not (self.app_dir / "index.js").exists():
            raise VisionError(f"no index.js in {self.app_dir}")
        if port_open(self.port):
            if self.port == DEFAULT_PORT and self.stop_running:
                stop_running_servers()
                for _ in range(20):
                    if not port_open(self.port):
                        break
                    time.sleep(0.25)
            if port_open(self.port):
                raise VisionError(f"port {self.port} is already in use")
        env = dict(os.environ)
        if self.port != DEFAULT_PORT:
            fd, self._shim = tempfile.mkstemp(prefix="waa_port_shim_", suffix=".js")
            with os.fdopen(fd, "w") as f:
                f.write(PORT_SHIM_JS)
            env["WAA_VISION_PORT"] = str(self.port)
            env["PORT"] = str(self.port)
            env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + f' --require "{self._shim}"').strip()
        self._log = open(self.log_path, "a") if self.log_path else subprocess.DEVNULL
        self.proc = subprocess.Popen(["node", "index.js"], cwd=self.app_dir, stdout=self._log,
                                     stderr=subprocess.STDOUT, env=env, start_new_session=True)
        deadline = time.time() + self.startup_timeout
        while time.time() < deadline:
            if port_open(self.port):
                return self
            if self.proc.poll() is not None:
                self.stop()
                raise VisionError(f"server exited with code {self.proc.returncode} before opening port {self.port}")
            time.sleep(0.15)
        self.stop()
        raise VisionError(f"server did not open port {self.port} within {self.startup_timeout:.0f}s")

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self._log not in (None, subprocess.DEVNULL):
            self._log.close()
        self._log = None
        if self._shim:
            try:
                os.unlink(self._shim)
            except OSError:
                pass
            self._shim = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()


# --------------------------------------------------------------------- capture

def _settle(page, settle_ms: int):
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    try:
        page.wait_for_load_state("networkidle", timeout=3000)
    except PlaywrightTimeout:
        pass                                    # apps that poll never go idle; the pause below is enough
    page.wait_for_timeout(settle_ms)


def _do_action(page, action: Dict[str, Any]):
    if "click" in action:
        page.click(action["click"], timeout=5000)
    elif "fill" in action:
        selector, value = action["fill"]
        page.fill(selector, str(value), timeout=5000)
    elif "select" in action:
        selector, value = action["select"]
        page.select_option(selector, str(value), timeout=5000)
    elif "press" in action:
        page.keyboard.press(action["press"])
    elif "wait_for" in action:
        page.wait_for_selector(action["wait_for"], timeout=5000)
    elif "wait_ms" in action:
        page.wait_for_timeout(int(action["wait_ms"]))
    else:
        raise ValueError(f"unknown action {action}")


def _tile_ranges(page_height: int, tile_height: int, max_tiles: int) -> List[List[int]]:
    """[top, height] of each tile. A sliver at the bottom is merged into the tile above it."""
    n = max(1, math.ceil(page_height / tile_height))
    ranges = [[i * tile_height, min(tile_height, page_height - i * tile_height)] for i in range(n)]
    if len(ranges) > 1 and ranges[-1][1] < tile_height // 10:
        ranges[-2][1] += ranges[-1][1]
        ranges.pop()
    return ranges[:max_tiles]


def _is_favicon(url: str) -> bool:
    return url.split("?")[0].endswith("favicon.ico")


def capture(app_dir: Path, views: Optional[List[Dict[str, Any]]], out_dir: Path, *, port: int = DEFAULT_PORT,
            prefix: str = "", tile_height: int = TILE_HEIGHT, max_tiles: int = MAX_TILES,
            stop_running: bool = True, settle_ms: int = 300) -> Capture:
    """Screenshot every view of the app in app_dir and measure its layout.

    Raises VisionError when nothing could be captured at all (callers that must not block a run
    catch it: the gate fails open). Problems inside one view are recorded in Capture.problems.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise VisionError("Python Playwright is not installed: pip install playwright && "
                          "python -m playwright install chromium") from e

    app_dir, out_dir = Path(app_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    views = views or DEFAULT_VIEWS
    cap = Capture()

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as e:
            raise VisionError(f"could not start Chromium: {e}") from e
        try:
            for index, view in enumerate(views):
                name = str(view.get("name") or f"view{index + 1}")
                widths = [int(w) for w in (view.get("widths") or [1280])]
                server = AppServer(app_dir, port, log_path=out_dir / "vision_server.log", stop_running=stop_running)
                server.start()
                info = {"name": name, "path": view.get("path", "/"), "seeded": view.get("seeded", ""),
                        "widths": widths, "pages": []}
                cap.views.append(info)
                try:
                    api = pw.request.new_context(base_url=server.base_url)
                    for step in view.get("setup") or []:
                        method, path = step.get("method", "POST"), step["path"]
                        for _ in range(int(step.get("repeat", 1))):
                            try:
                                resp = api.fetch(path, method=method, data=step.get("json"))
                                if resp.status >= 400:
                                    cap.problems.append(f"{name}: setup {method} {path} returned {resp.status}")
                                    break
                            except Exception as e:
                                cap.problems.append(f"{name}: setup {method} {path} failed: {e}")
                                break
                    api.dispose()

                    for width in widths:
                        context = browser.new_context(viewport={"width": width, "height": tile_height},
                                                      device_scale_factor=1, timezone_id="UTC", locale="en-US")
                        page = context.new_page()
                        if view.get("now"):                 # the page's "today" matches the seeded data
                            page.clock.set_fixed_time(view["now"])
                        runtime: List[Dict[str, Any]] = []

                        def on_page_error(err, runtime=runtime):
                            runtime.append({"kind": "page-error", "detail": f"uncaught exception: {str(err)[:300]}"})

                        def on_console(msg, runtime=runtime):
                            if msg.type != "error" or msg.text.startswith("Failed to load resource"):
                                return                                  # failed requests are reported below
                            runtime.append({"kind": "console-error", "detail": f"console error: {msg.text[:300]}"})

                        def on_response(resp, runtime=runtime, base=server.base_url):
                            if resp.status >= 400 and not _is_favicon(resp.url):
                                runtime.append({"kind": "http-error", "detail":
                                                f"{resp.request.method} {resp.url.replace(base, '')} returned {resp.status}"})

                        page.on("pageerror", on_page_error)
                        page.on("console", on_console)
                        page.on("response", on_response)

                        url = server.base_url + view.get("path", "/")
                        try:
                            page.goto(url, wait_until="load", timeout=15000)
                            page.add_style_tag(content=FREEZE_CSS)
                            _settle(page, settle_ms)
                            for action in view.get("actions") or []:
                                try:
                                    _do_action(page, action)
                                except Exception as e:
                                    cap.problems.append(f"{name} at {width}px: action {json.dumps(action)} failed: "
                                                        f"{str(e).splitlines()[0][:200]}")
                            if view.get("actions"):
                                _settle(page, settle_ms)

                            probe = page.evaluate(PROBE_JS, {"minContrast": MIN_CONTRAST})
                            page_height = int(probe["page"]["height"])
                            ranges = _tile_ranges(page_height, tile_height, max_tiles)
                            for i, (top, height) in enumerate(ranges):
                                path = out_dir / f"{prefix}{name}_{width}_{i + 1}.png"
                                page.screenshot(path=str(path), full_page=True, animations="disabled", caret="hide",
                                                clip={"x": 0, "y": top, "width": width, "height": height})
                                cap.shots.append(Shot(view=name, width=width, tile=i + 1, tiles=len(ranges),
                                                      path=str(path), url=url,
                                                      viewport={"width": width, "height": tile_height},
                                                      y=top, height=height, page_height=page_height))
                            info["pages"].append({"width": width, "page_width": probe["page"]["width"],
                                                  "page_height": page_height, "tiles": len(ranges),
                                                  "elements": probe["counts"]["elements"]})
                            for f in probe["findings"]:
                                f.update(view=name, width=width,
                                         tile=min(len(ranges), int(f.get("y", 0) // tile_height) + 1))
                                cap.raw_findings.append(f)
                        except Exception as e:
                            cap.problems.append(f"{name} at {width}px: {str(e).splitlines()[0][:300]}")
                        seen = set()
                        for f in runtime:
                            if f["detail"] in seen:
                                continue
                            seen.add(f["detail"])
                            f.update(view=name, width=width, selector="", sig=f["detail"], tile=None)
                            cap.raw_findings.append(f)
                        context.close()
                finally:
                    server.stop()
        finally:
            browser.close()

    cap.findings = summarize(cap.raw_findings)
    if not cap.shots:
        raise VisionError("no screenshot could be taken: " + "; ".join(cap.problems or ["unknown reason"]))
    return cap


# ------------------------------------------------------------------------ cli

def load_views(views_file: Path, app: str) -> List[Dict[str, Any]]:
    data = json.loads(Path(views_file).read_text(encoding="utf-8"))
    if app not in data:
        raise KeyError(f"{app} not in {views_file} (has: {', '.join(sorted(data))})")
    return data[app]["views"]


def main(argv=None):
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Screenshot an app and print the layout probe findings.")
    ap.add_argument("app_dir", help="folder with index.js")
    ap.add_argument("--app", help="entry in the views file; default: the views in <app_dir>/.waa/config.json")
    ap.add_argument("--views-file", default=str(root / "experiments" / "vision_views.json"))
    ap.add_argument("--out", default=None, help="where to save the PNG tiles (default <app_dir>/.waa/shots)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--json", action="store_true", help="print the whole result as JSON")
    args = ap.parse_args(argv)

    app_dir = Path(args.app_dir)
    if args.app:
        views = load_views(Path(args.views_file), args.app)
    else:
        cfg_path = app_dir / ".waa" / "config.json"
        cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
        views = (cfg.get("vision") or {}).get("views")
    out = Path(args.out) if args.out else app_dir / ".waa" / "shots"
    cap = capture(app_dir, views, out, port=args.port)
    if args.json:
        print(json.dumps(cap.to_json(), indent=2))
        return
    for s in cap.shots:
        print(f"shot  {s.view} {s.width}px tile {s.tile}/{s.tiles} (page {s.page_height}px high) -> {s.path}")
    print(f"{len(cap.findings)} finding group(s) from {len(cap.raw_findings)} raw finding(s)")
    if cap.findings:
        print(cap.findings_text())
    for p in cap.problems:
        print("problem:", p)


if __name__ == "__main__":
    main(sys.argv[1:])
