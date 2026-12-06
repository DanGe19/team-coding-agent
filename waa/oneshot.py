"""
One-shot mode: the LLM gets the instruction once and must emit the whole
project in a single response. No tools, no test feedback, no second turn.

This is the "LLM-only" baseline used in several multi-agent papers (e.g. Donato
et al. 2026): it isolates how much of a team's gain comes from *iteration with
tools* versus from *role division*. The harness does only two mechanical things
afterwards: write the files, run `npm install` so the evaluator can run tests.

Config: {"mode": "oneshot", "oneshot": {"max_tokens": 32000}}
"""
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, List, Tuple

from .agent import Agent
from .events import EventLog
from .logger import Logger

FILE_RE = re.compile(r'<file path="([^"\n]+)">\n?(.*?)</file>', re.S)

SYSTEM_PROMPT = """You are an expert full-stack engineer. You will receive the complete specification of a web application. Produce the ENTIRE project in this single response: there is no second turn, no tool, no way to run anything. Write every file the project needs (package.json, the server, every file under public/, test files if the spec asks for them, config files).

Output format - nothing but file blocks, each exactly like this:

<file path="relative/path.ext">
...full file contents...
</file>

Rules:
- Paths are relative to the project root; create the directory structure through the paths.
- Give complete files, never fragments or "..." placeholders.
- Follow the specification literally: exact routes, status codes, field names, element ids, text formats.
- Do not write anything outside <file> blocks.
"""


class OneShotRunner:
    def __init__(self, working_dir: Path, debug: bool = False):
        self.working_dir = Path(working_dir)
        self.debug = debug
        probe = Agent(self.working_dir)          # reuse the LLM factory
        self.config = json.loads((self.working_dir / ".waa" / "config.json").read_text(encoding="utf-8"))
        probe.config = self.config
        self.llm = probe.initialize_llm()
        cfg = self.config.get("oneshot", {}) or {}
        if hasattr(self.llm, "max_tokens"):
            self.llm.max_tokens = int(cfg.get("max_tokens", 32000))
        if hasattr(self.llm, "stop_sequences"):
            self.llm.stop_sequences = []           # the tool-call stop sequence must not cut the answer
        logs = self.working_dir / ".waa" / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.logger = Logger(logs / "oneshot.log", debug)
        self.events = EventLog(self.working_dir)
        ins = self.working_dir / ".waa" / "instruction.md"
        self.instruction = ins.read_text(encoding="utf-8") if ins.exists() else ""

    # ------------------------------------------------------------------ helpers
    def _parse(self, text: str) -> List[Tuple[str, str]]:
        files = []
        for m in FILE_RE.finditer(text):
            path = m.group(1).strip()
            if path.startswith("/") or ".." in Path(path).parts:
                continue
            files.append((path, m.group(2)))
        return files

    def _write(self, files: List[Tuple[str, str]]) -> List[str]:
        written = []
        for path, content in files:
            if path.startswith(".waa/"):
                continue
            p = self.working_dir / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            written.append(path)
        return written

    # ------------------------------------------------------------------ run
    def run(self) -> Dict[str, Any]:
        self.logger.log("=== ONE-SHOT MODE: single LLM call, no tools ===")
        self.events.emit("run_start", role="oneshot", data={"mode": "oneshot"})
        messages = [{"role": "user", "content": f"# Specification\n\n{self.instruction}\n\nNow output the whole project as <file> blocks."}]
        t0 = time.time()
        self.events.emit("llm_query", role="oneshot", data={"turn": 1})
        text = self.llm.generate([{"role": "system", "content": SYSTEM_PROMPT}, *messages])
        latency = time.time() - t0
        self.logger.log(f"LLM RESPONSE ({len(text)} chars, {latency:.1f}s)")
        self.logger.log(text[:4000] + ("..." if len(text) > 4000 else ""))
        self.events.emit("llm_response", role="oneshot", data={"turn": 1, "chars": len(text)})

        files = self._parse(text)
        written = self._write(files)
        truncated = bool(text) and not text.rstrip().endswith("</file>")
        self.logger.log(f"wrote {len(written)} files: {written}" + ("  [response looks truncated]" if truncated else ""))
        for w in written:
            self.events.emit("tool_result", role="oneshot", data={"tool": "fs.write", "path": w, "ok": True})

        if (self.working_dir / "package.json").exists():
            r = subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=self.working_dir,
                               capture_output=True, text=True, timeout=600)
            self.logger.log(f"npm install exit {r.returncode}")

        usage = self.llm.usage.snapshot() if hasattr(self.llm, "usage") else {}
        usage.update({"role": "oneshot", "log": "oneshot", "turns": 1, "terminated": True,
                      "model": getattr(self.llm, "model_name", "mock"), "cost_is_estimate": True})
        path = self.working_dir / ".waa" / "usage.json"
        entries = []
        if path.exists():
            try:
                entries = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                entries = []
        entries.append(usage)
        path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
        summary = {"mode": "oneshot", "files": written, "truncated": truncated, "usage": usage}
        (self.working_dir / ".waa" / "oneshot_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        self.events.emit("run_end", role="oneshot", data={"turns": 1, "terminated": True, "usage": usage})
        self.logger.log(f"USAGE: calls={usage.get('calls')} tokens={usage.get('total_tokens')} cost~${usage.get('cost_usd')}")
        return summary
