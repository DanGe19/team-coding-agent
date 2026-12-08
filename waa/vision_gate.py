"""
The visual gate of the vision loop.

When the coding agent says <terminate>, the harness (not the model) opens the app in a browser,
takes screenshots (waa.vision.capture) and has them reviewed (waa.vision_critic.critique). If the
review reports a high-severity issue and rounds are left, the issues go back to the agent as a user
message and its loop continues. The agent gets no new tool and its system prompt does not change,
so a run with the gate differs from a baseline run only by that message.

Config (.waa/config.json):

    "vision": {
      "enabled": true,
      "max_rounds": 2,          how many times the gate may send the agent back (default 2)
      "app": "park_waits",      look the views up in experiments/vision_views.json ...
      "views": [...],           ... or list them here (wins over "app"); neither: the home page at 1280px
      "views_file": "...",      another lookup file for "app"
      "mode": "both",           what the critic may use: "both", "probe" (measurements only) or "image"
      "port": 3000,
      "model": "...", "pricing": {...}, "mock_responses": [...]      the critic's own model client
    }

What it leaves behind in the working directory:

    .waa/shots/r<check>_<view>_<width>_<tile>.png    check 1 is "before", the last check is "after"
    .waa/vision.json                                 one record per check, plus totals for the runner
    .waa/usage.json                                  one more entry, with role "vision"
    events `screenshot` (one per image) and `visual_check` (one per check)

The gate fails open: when the browser or the server cannot start, or the review cannot be used,
the failure is recorded and the run ends exactly as it would have without the gate.
"""
import json
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import vision_critic
from .vision import DEFAULT_PORT, DEFAULT_VIEWS, Capture, capture, load_views

REPO_VIEWS_FILE = Path(__file__).resolve().parent.parent / "experiments" / "vision_views.json"
MODES = {"both": (True, True), "image": (True, False), "probe": (False, True)}   # (use_images, use_probe)
MAX_ISSUES_IN_MESSAGE = 8
SPEC_HEADING = re.compile(r"^# Original specification\s*$", re.MULTILINE)


def critic_spec(instruction: str) -> str:
    """The specification the critic reviews against.

    A bug-fix task puts a bug report in front of the original specification. The critic gets only
    the specification, so that it judges the page and not the report.
    """
    m = SPEC_HEADING.search(instruction or "")
    return instruction[m.end():].strip() if m else (instruction or "")


def resolve_views(settings: Dict[str, Any], working_dir: Path) -> List[Dict[str, Any]]:
    """Views from the task's config: "views", else "app" looked up in the views file, else the home page."""
    if settings.get("views"):
        return list(settings["views"])
    app = settings.get("app")
    if app:
        path = Path(settings.get("views_file") or REPO_VIEWS_FILE)
        if not path.is_absolute():
            path = Path(working_dir) / path
        return load_views(path, app)
    return [dict(v) for v in DEFAULT_VIEWS]


def feedback_message(issues: List[Dict[str, Any]], findings_text: str, round_no: int, max_rounds: int) -> str:
    """The user message that sends the agent back to work. Only high issues are passed on."""
    ranked = [i for i in issues if i["severity"] == "high"]
    lines = [
        f"VISUAL REVIEW: not finished yet (review round {round_no} of {max_rounds}).",
        "The app was opened in a browser, screenshots were taken and reviewed against the specification. "
        "The review found problems that a user would see:",
        "",
    ]
    for n, issue in enumerate(ranked[:MAX_ISSUES_IN_MESSAGE], 1):
        lines.append(f"{n}. View \"{issue.get('view', '')}\": {issue['what']}")
        if issue.get("selector"):
            lines.append(f"   Element: {issue['selector']}")
        if issue.get("how_to_fix"):
            lines.append(f"   Suggested fix: {issue['how_to_fix']}")
    if findings_text:
        lines += ["", "Measured in the page (exact):", findings_text]
    lines += [
        "",
        "The reviewer saw only screenshots and can be wrong about small details, so check each point against "
        "the code and the specification first. Fix what is really wrong; if the code already does what the "
        "specification says, leave that point alone. Keep the change small, do not modify the tests, and make "
        "sure the provided tests still pass. The dev server was stopped for the review; start it again "
        "with npm.start if you need it. When you are done, end the session again in the usual way and the app "
        "will be reviewed once more.",
    ]
    return "\n".join(lines)


class VisionGate:
    def __init__(self, working_dir: Path, config: Dict[str, Any], *,
                 emit: Optional[Callable[..., None]] = None, log: Optional[Callable[[str], None]] = None,
                 llm=None):
        self.working_dir = Path(working_dir)
        self.config = config
        self.settings: Dict[str, Any] = config.get("vision") or {}
        self.enabled = bool(self.settings.get("enabled"))
        self.max_rounds = int(self.settings.get("max_rounds", 2))
        self.mode = self.settings.get("mode", "both")
        if self.mode not in MODES:
            raise ValueError(f"vision.mode must be one of {sorted(MODES)}, not {self.mode!r}")
        self.port = int(self.settings.get("port", DEFAULT_PORT))
        self.shots_dir = self.working_dir / ".waa" / "shots"
        self._emit = emit or (lambda type, **data: None)
        self._log = log or (lambda msg: None)
        self.llm = llm
        self._usage_start: Dict[str, Any] = {}
        self.questions: Dict[str, List[str]] = {}      # the critic's questions per view, asked once per run
        self.checks: List[Dict[str, Any]] = []
        self.rejections = 0

    # ------------------------------------------------------------------ one check

    def check(self, turn: int, turns_left: int) -> Optional[str]:
        """Review the app once. Returns the message for the agent when it has to go on, None to let the run end."""
        n = len(self.checks) + 1
        t0 = time.time()
        record: Dict[str, Any] = {"check": n, "turn": turn, "verdict": "error", "rejected": False, "issues": [],
                                  "shots": [], "findings": 0, "usage": {}}
        message = None
        try:
            message = self._review(n, turns_left, record)
        except Exception as e:      # fail open: the gate must never break a run
            record["error"] = f"{type(e).__name__}: {e}"
            self._log(f"VISION: check {n} could not be completed ({record['error']}); the run ends without it")
        record["sec"] = round(time.time() - t0, 1)
        self.checks.append(record)
        self._emit("visual_check", **record)
        self._write_summary()
        return message

    def _review(self, n: int, turns_left: int, record: Dict[str, Any]) -> Optional[str]:
        if not (self.working_dir / "index.js").exists():
            raise FileNotFoundError("no index.js to start")
        try:
            views = resolve_views(self.settings, self.working_dir)
        except Exception as e:
            self._log(f"VISION: views not found ({e}); reviewing the home page only")
            views = [dict(v) for v in DEFAULT_VIEWS]

        self._log(f"VISION: check {n}: capturing {len(views)} view(s)")
        cap: Capture = capture(self.working_dir, views, self.shots_dir, port=self.port, prefix=f"r{n}_")
        for s in cap.shots:
            rel = self._rel(s.path)
            record["shots"].append(rel)
            self._emit("screenshot", path=rel, url=s.url, viewport=s.viewport, view=s.view, width=s.width,
                       tile=s.tile, tiles=s.tiles, check=n)
        record["findings"] = len(cap.findings)
        record["problems"] = cap.problems

        if self.llm is None:
            self.llm = vision_critic.make_critic_llm(self.config)
            self._usage_start = self.llm.usage.snapshot() if hasattr(self.llm, "usage") else {}
        instruction = (self.working_dir / ".waa" / "instruction.md").read_text(encoding="utf-8")
        use_images, use_probe = MODES[self.mode]
        result = vision_critic.critique(cap, critic_spec(instruction), self.llm, use_images=use_images,
                                        use_probe=use_probe, questions=self.questions)
        record.update(verdict=result["verdict"], issues=result["issues"], usage=result["usage"])
        high = sum(1 for i in result["issues"] if i["severity"] == "high")
        self._log(f"VISION: check {n}: {result['verdict']}, {high} high issue(s) of {len(result['issues'])}, "
                  f"{len(cap.shots)} screenshot(s), {len(cap.findings)} measurement(s)")

        if result["verdict"] != "fail":
            return None
        if self.rejections >= self.max_rounds:
            self._log(f"VISION: all {self.max_rounds} round(s) are used up; the run ends with open issues")
            return None
        if turns_left <= 0:
            self._log("VISION: no turns left; the run ends with open issues")
            return None
        self.rejections += 1
        record["rejected"] = True
        findings_text = cap.findings_text() if use_probe else ""
        return feedback_message(result["issues"], findings_text, self.rejections, self.max_rounds)

    # ------------------------------------------------------------------- records

    def _rel(self, path: str) -> str:
        try:
            return str(Path(path).resolve().relative_to(self.working_dir.resolve()))
        except ValueError:
            return str(path)

    def summary(self) -> Dict[str, Any]:
        """Totals for the experiment runner (vision_rounds, vision_issues, gate_fired ...)."""
        done = [c for c in self.checks if c["verdict"] in ("pass", "fail")]
        return {
            "enabled": self.enabled, "mode": self.mode, "max_rounds": self.max_rounds,
            "gate_fired": bool(self.checks),
            "checks": len(self.checks),
            "rounds": self.rejections,
            "errors": len(self.checks) - len(done),
            "issues_first": len([i for i in done[0]["issues"] if i["severity"] == "high"]) if done else 0,
            "issues_last": len([i for i in done[-1]["issues"] if i["severity"] == "high"]) if done else 0,
            "first_verdict": done[0]["verdict"] if done else "",
            "final_verdict": done[-1]["verdict"] if done else "",
            "usage": self.usage_entry() or {},
            "history": self.checks,
        }

    def _write_summary(self):
        try:
            path = self.working_dir / ".waa" / "vision.json"
            path.write_text(json.dumps(self.summary(), indent=2), encoding="utf-8")
        except Exception as e:
            self._log(f"VISION: could not write vision.json: {e}")

    def usage_entry(self) -> Optional[Dict[str, Any]]:
        """The critic's usage in the shape of the other .waa/usage.json entries; None when it made no call."""
        if self.llm is None or not hasattr(self.llm, "usage"):
            return None
        report = self.llm.usage.diff(self._usage_start)
        if not report.get("calls"):
            return None
        report.update({"role": "vision", "log": "vision", "checks": len(self.checks), "rounds": self.rejections})
        return report

    def write_usage(self):
        """Append the critic's usage to .waa/usage.json. Call once, when the run is over."""
        entry = self.usage_entry()
        if entry is None:
            return
        path = self.working_dir / ".waa" / "usage.json"
        entries = []
        if path.exists():
            try:
                entries = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                entries = []
        entries.append(entry)
        path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
