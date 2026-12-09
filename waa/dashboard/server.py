"""
Mission control: a local web dashboard for WAA runs.

    python -m waa.dashboard                   # every folder with a recorded run under the current dir
    python -m waa.dashboard targets/kanban    # one folder (can be started before the run)
    python -m waa.dashboard --demo            # synthetic run, to see live mode without an API key

The page reads `.waa/events.jsonl` (docs/EVENTS.md). The only other things it reads are the
test reports that scoring leaves in the same folder, for the Final score card (score.py),
and the vision gate's screenshots in `.waa/shots/`, for the Vision card.

Live view works by tailing that file by byte offset, not by EventLog.subscribe():
subscribers only fire inside the process that emits, and the dashboard runs in a
separate process from `waa`. Replay is the same data read from offset 0.

HTTP API (GET and JSON, except where noted):
    /api/sources                          folders that can be watched
    /api/events?source=ID&offset=N&fid=F  events appended after byte N of that folder's file
    /api/score?source=ID                  visible, hidden and visual test results, once the folder has been scored
    /api/shot?source=ID&path=P            one screenshot (an image, not JSON); P is the `path` of a `screenshot` event
    POST /api/score/reset?source=ID       delete that folder's test reports, so that it is not scored; answers like /api/score

The reset is the only request that changes anything on disk, and those report files are all it deletes.
"""
import hashlib
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import parse_qs, urlsplit

from .score import read_score, reset_score

STATIC_DIR = Path(__file__).parent / "static"
STATIC_FILES = {
    "index.html": "text/html; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "model.js": "text/javascript; charset=utf-8",
}

SHOT_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}

SKIP_DIRS = {"node_modules", "__pycache__"}
MAX_DEPTH = 4                    # repo root -> experiments/reference/hw3_built/<target>
MAX_CHUNK = 2 * 1024 * 1024      # bytes of events returned per request


def events_path(working_dir: Path) -> Path:
    return Path(working_dir) / ".waa" / "events.jsonl"


# ------------------------------------------------------------------ discovery

def _scan(folder: Path, depth: int, out: List[Path]):
    if events_path(folder).is_file():
        out.append(folder)
        return                   # below a run folder is the generated app, not more runs
    if depth >= MAX_DEPTH:
        return
    try:
        children = sorted(e.path for e in os.scandir(folder)
                          if e.is_dir(follow_symlinks=False)
                          and not e.name.startswith(".") and e.name not in SKIP_DIRS)
    except OSError:
        return
    for child in children:
        _scan(Path(child), depth + 1, out)


def discover(roots: Iterable[Path]) -> List[Dict[str, Any]]:
    """Folders to offer in the page. A root that is itself a working dir (has `.waa/`)
    is listed even before its first event; any other root is searched for recorded runs."""
    cwd = Path.cwd().resolve()
    sources: Dict[str, Dict[str, Any]] = {}
    for root in roots:
        root = Path(root).resolve()
        if (root / ".waa").is_dir():
            found = [root]
        else:
            found = []
            _scan(root, 0, found)
        for folder in found:
            try:                                     # inside the current dir: the path you would type
                sid = folder.relative_to(cwd).as_posix()
                name = folder.name if sid == "." else sid
            except ValueError:                       # elsewhere: keep the label short, the id unique
                sid = folder.as_posix()
                name = (Path(root.name) / folder.relative_to(root)).as_posix()
            try:
                st = events_path(folder).stat()
                size, mtime = st.st_size, st.st_mtime
            except OSError:
                size, mtime = 0, 0.0
            sources.setdefault(sid, {"id": sid, "name": name, "path": folder,
                                     "has_events": size > 0, "size": size, "mtime": mtime})
    sources = list(sources.values())
    sources.sort(key=lambda s: (-s["mtime"], s["name"]))    # most recently active first
    return sources


# -------------------------------------------------------------------- tailing

def read_events(path: Path, offset: int = 0, fid: str = "") -> Dict[str, Any]:
    """Events appended to `path` after byte `offset`.

    Only complete lines are consumed, so a line the agent is still writing is
    returned by a later call instead of being dropped. `fid` fingerprints the
    file's first line; when it no longer matches (the folder was wiped and a new
    run started) reading restarts from 0 and `reset` tells the page to clear.
    """
    out: Dict[str, Any] = {"events": [], "offset": 0, "fid": "", "reset": False, "more": False}
    try:
        f = open(path, "rb")
    except OSError:
        out["reset"] = offset > 0
        return out
    with f:
        size = os.fstat(f.fileno()).st_size
        first = f.readline()
        current = hashlib.md5(first).hexdigest()[:12] if first.endswith(b"\n") else ""
        if offset and (offset > size or fid != current):
            offset, out["reset"] = 0, True
        f.seek(offset)
        chunk = f.read(MAX_CHUNK)
        if len(chunk) == MAX_CHUNK and b"\n" not in chunk:
            chunk += f.readline()            # one line longer than a whole chunk
        end = chunk.rfind(b"\n") + 1
        for line in chunk[:end].splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                out["events"].append(event)
        out.update(offset=offset + end, fid=current, more=len(chunk) >= MAX_CHUNK)
    return out


# ---------------------------------------------------------------- screenshots

def shot_path(working_dir: Path, rel: str) -> Optional[Path]:
    """The image file that a `screenshot` event's `path` names, or None.

    Event paths are relative to the run folder (`.waa/shots/r1_board_1280_1.png`). The path
    comes from the page, so it is only followed when it ends up, symlinks resolved, at an
    image inside that folder's `.waa/shots/`: nothing else in or outside the run is reachable.
    """
    if not rel:
        return None
    shots = (Path(working_dir) / ".waa" / "shots").resolve()
    try:
        target = (Path(working_dir) / rel).resolve()     # an absolute `rel` replaces the folder; checked below
        target.relative_to(shots)
    except (OSError, ValueError):
        return None
    if target.suffix.lower() not in SHOT_TYPES or not target.is_file():
        return None
    return target


# ----------------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "waa-dashboard"

    def log_message(self, format, *args):    # keep the terminal quiet; the page polls every second
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        try:
            if url.path == "/":
                self._static("index.html")
            elif url.path.startswith("/static/"):
                self._static(url.path[len("/static/"):])
            elif url.path == "/api/sources":
                self._sources()
            elif url.path == "/api/events":
                self._events(query)
            elif url.path == "/api/score":
                self._score(query)
            elif url.path == "/api/shot":
                self._shot(query)
            else:
                self._json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass                             # the browser tab went away mid-response

    def do_POST(self):
        url = urlsplit(self.path)
        try:
            if url.path == "/api/score/reset":
                self._reset_score(parse_qs(url.query))
            else:
                self._json({"error": "not found"}, 404)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _sources(self):
        sources = self.server.refresh()
        self._json({
            "roots": [str(r) for r in self.server.roots],
            "sources": [{k: v for k, v in s.items() if k != "path"} for s in sources],
        })

    def _events(self, query: Dict[str, List[str]]):
        source = self.server.lookup(query.get("source", [""])[0])
        if source is None:
            return self._json({"error": "unknown source"}, 404)
        try:
            offset = max(0, int(query.get("offset", ["0"])[0]))
        except ValueError:
            return self._json({"error": "offset must be an integer"}, 400)
        self._json(read_events(events_path(source["path"]), offset, query.get("fid", [""])[0]))

    def _score(self, query: Dict[str, List[str]]):
        source = self.server.lookup(query.get("source", [""])[0])
        if source is None:
            return self._json({"error": "unknown source"}, 404)
        score = read_score(source["path"], source["id"])
        if Path(source["path"]) in self.server.synthetic:      # the demo folder: nothing there can be scored
            score.update(synthetic=True, command=None)
        self._json(score)

    def _reset_score(self, query: Dict[str, List[str]]):
        # Any web page open in the same browser can make it POST here. The browser names the
        # sending page in `Origin`, so a request from another site is told apart and refused.
        origin = self.headers.get("Origin")
        if origin is not None and urlsplit(origin).netloc != self.headers.get("Host", ""):
            return self._json({"error": "request from another site refused"}, 403)
        source = self.server.lookup(query.get("source", [""])[0])
        if source is None:
            return self._json({"error": "unknown source"}, 404)
        if Path(source["path"]) in self.server.synthetic:
            return self._json({"error": "the demo's score cannot be reset"}, 400)
        try:
            removed = reset_score(source["path"])
        except OSError as e:
            return self._json({"error": f"a test report could not be deleted: {e}"}, 500)
        self._json({**read_score(source["path"], source["id"]), "removed": removed})

    def _shot(self, query: Dict[str, List[str]]):
        source = self.server.lookup(query.get("source", [""])[0])
        if source is None:
            return self._json({"error": "unknown source"}, 404)
        path = shot_path(source["path"], query.get("path", [""])[0])
        try:
            body = path.read_bytes() if path else None
        except OSError:
            body = None
        if body is None:
            return self._json({"error": "no such screenshot"}, 404)
        self._send(200, SHOT_TYPES[path.suffix.lower()], body)

    def _static(self, name: str):
        ctype = STATIC_FILES.get(name)       # whitelist: nothing else on disk is reachable
        if ctype is None:
            return self._json({"error": "not found"}, 404)
        self._send(200, ctype, (STATIC_DIR / name).read_bytes())

    def _json(self, obj: Any, status: int = 200):
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _send(self, status: int, ctype: str, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, roots: Iterable[Path]):
        super().__init__(address, Handler)
        self.roots = [Path(r) for r in roots]
        self._sources: Dict[str, Dict[str, Any]] = {}
        self.synthetic: set = set()          # resolved folders that hold a demo, not a real run

    def refresh(self) -> List[Dict[str, Any]]:
        sources = discover(self.roots)
        self._sources = {s["id"]: s for s in sources}
        return sources

    def lookup(self, source_id: str) -> Optional[Dict[str, Any]]:
        """Resolve an id from the page. Ids only ever map to discovered folders,
        so a request cannot name an arbitrary path."""
        if source_id not in self._sources:
            self.refresh()
        return self._sources.get(source_id)


def make_server(roots: Iterable[Path], host: str = "127.0.0.1", port: int = 8765) -> DashboardServer:
    return DashboardServer((host, port), roots)
