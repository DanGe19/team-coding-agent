"""
Long-term memory: lessons that survive from one run to the next.

Enabled from .waa/config.json:

    "memory": {
        "enabled": true,
        "store": "~/.waa/memory.json",   # must live OUTSIDE the working dir (runs are throwaway copies)
        "top_k": 5,                      # lessons added to the prompt
        "learn": true                    # false = frozen store: read lessons, never write new ones
    }

Before a run : pick the lessons that fit the instruction, add them to the system prompt.
After a run  : condense events.jsonl into a digest, ask the LLM once for a few reusable lessons,
               store the new ones.

In team mode the orchestrator does both once per run; the planner and the coder see the lessons,
the reviewer does not, so its judgement stays independent.

Lessons only come from what the agent itself saw. Hidden tests run after the agent has exited and
never reach the event stream.
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from .events import EventLog
from .llm import LanguageModel, append_usage
from .logger import Logger

DEFAULT_STORE = "~/.waa/memory.json"
MAX_NEW_LESSONS = 5
MAX_LESSON_CHARS = 300
DUPLICATE_SIMILARITY = 0.6
GENERAL_SCORE = 0.4        # head start for lessons that apply to any task
MIN_SPECIFIC_MATCHES = 2   # shared words a task-specific lesson needs to be considered

LESSONS_RE = re.compile(r"<lessons>\s*(.*?)\s*</lessons>", re.DOTALL)
STOPWORDS = set("a an and any are as at be before after by do for from has have in is it its must not of on or "
                "so that the then this to use when with you your".split())


def _words(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOPWORDS}


# ------------------------------------------------------------------------------ store


class MemoryStore:
    """A JSON file of lessons: {text, scope, tags, source, created, seen}."""

    def __init__(self, path: Path, max_lessons: int = 100):
        self.path = Path(path).expanduser()
        self.max_lessons = max_lessons
        self.lessons: List[Dict[str, Any]] = []
        if self.path.exists():
            try:
                self.lessons = json.loads(self.path.read_text(encoding="utf-8"))["lessons"]
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                # Starting empty would overwrite the file and silently turn the run into a baseline.
                raise ValueError(f"Memory store {self.path} is not readable: {e}. Fix or delete it.")

    def add(self, lessons: List[Dict[str, Any]], source: str) -> List[Dict[str, Any]]:
        """Store lessons and return the new ones. A near-duplicate from another run counts as seen again."""
        added = []
        for lesson in lessons:
            twin = self._find_similar(lesson["text"])
            if twin is None:
                entry = {**lesson, "source": source, "seen": 1,
                         "created": datetime.now().isoformat(timespec="seconds")}
                self.lessons.append(entry)
                added.append(entry)
            elif twin["source"] != source:
                twin["seen"] += 1
        while len(self.lessons) > self.max_lessons:
            # min() returns the first match, so among equally seen lessons the oldest goes
            self.lessons.remove(min(self.lessons, key=lambda x: x["seen"]))
        if lessons:
            self._save()
        return added

    def retrieve(self, query: str, k: int) -> List[Dict[str, Any]]:
        """The k best lessons for a task description, by keyword overlap (no LLM call)."""
        query_words = _words(query)
        scored = []
        for i, lesson in enumerate(self.lessons):
            tags = _words(" ".join(lesson["tags"]))
            words = _words(lesson["text"]) | tags
            keywords = tags or words
            score = len(keywords & query_words) / max(1, len(keywords))
            if lesson["scope"] == "general":
                score += GENERAL_SCORE
            elif len(words & query_words) < MIN_SPECIFIC_MATCHES:
                continue
            scored.append((score, lesson["seen"], i, lesson))
        scored.sort(key=lambda s: s[:3], reverse=True)
        return [s[3] for s in scored[:k]]

    def _find_similar(self, text: str) -> Optional[Dict[str, Any]]:
        new = _words(text)
        for lesson in self.lessons:
            old = _words(lesson["text"])
            if len(new & old) / max(1, len(new | old)) >= DUPLICATE_SIMILARITY:
                return lesson
        return None

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps({"lessons": self.lessons}, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)


# ----------------------------------------------------------------------------- digest


def _clip(text: Any, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + "..."


def build_digest(instruction: str, events: List[Dict[str, Any]]) -> str:
    """Condense one run into a short text: problems (with what the agent concluded) and a step list."""
    problems: List[str] = []
    steps: List[str] = []
    tests: Dict[str, str] = {}
    awaiting_diagnosis = False
    context: Optional[int] = None   # input tokens of the previous LLM call in the same role run
    peak = 0

    def problem(text: str):
        nonlocal awaiting_diagnosis
        problems.append("- " + text)
        awaiting_diagnosis = True

    for e in events:
        d, t = e["data"], e["type"]
        if t == "run_start":
            context, awaiting_diagnosis = None, False
            steps.append(f"[{e['role']}]")
        elif t == "llm_response":
            tokens = (d.get("usage") or {}).get("input_tokens", 0)
            if context is not None and tokens - context >= 500:
                steps[-1] += f" (+{tokens - context} tokens)"
            context, peak = tokens, max(peak, tokens)
            if awaiting_diagnosis:
                problems[-1] += f"\n  agent then said: {_clip(d.get('text', ''), 250)}"
                awaiting_diagnosis = False
        elif t == "tool_call":
            args = d.get("arguments") or {}
            target = args.get("path") or args.get("test_file") or ""
            steps.append(f"{d.get('tool')} {_clip(target, 60)}".strip())
        elif t == "tool_result" and not d.get("ok"):
            steps[-1] += " FAILED"
            problem(f"{d.get('tool')} failed: {_clip(d.get('error'), 250)}")
        elif t == "test_result":
            s = d.get("summary") or {}
            outcome = "all passed" if d.get("passed") else f"{s.get('failed', '?')} failed, {s.get('passed', '?')} passed"
            tests[f"{d.get('tool')} {d.get('test_file') or ''}".strip()] = outcome
            if not d.get("passed"):
                steps[-1] += " TESTS FAILED"
                problem(f"{d.get('tool')}: {outcome}")
        elif t == "parse_error":
            problem(f"malformed tool call: {_clip(d.get('error'), 250)}")
        elif t == "review_verdict" and d.get("verdict") == "REJECT":
            issues = "; ".join(f"{i.get('where', '')}: {i.get('what', '')} (fix: {i.get('how_to_fix', '')})"
                               for i in d.get("issues", []))
            problems.append(f"- reviewer rejected the work: {_clip(d.get('summary'), 150)} {_clip(issues, 350)}")
            awaiting_diagnosis = False

    if len(problems) > 12:
        problems = problems[:12] + [f"- ... {len(problems) - 12} more"]
    if len(steps) > 80:
        steps = steps[:40] + [f"... {len(steps) - 80} steps skipped ..."] + steps[-40:]

    return "\n".join([
        "## Task", _clip(instruction, 2000),
        "", "## Outcome",
        f"LLM calls: {sum(e['type'] == 'llm_response' for e in events)}, largest context: {peak} tokens",
        *[f"last result of {name}: {outcome}" for name, outcome in tests.items()],
        "", "## Problems", *(problems or ["(none)"]),
        "", "## Steps (+N tokens = how much the step enlarged the context of every later call)", *steps,
    ])


# ---------------------------------------------------------------------------- lessons

LESSON_WRITER_PROMPT = f"""You maintain the long-term memory of a coding agent that builds Node.js/Express web apps. \
You get a digest of one finished run. Write the lessons that would make FUTURE runs, usually on different apps, \
more correct or cheaper.

Rules:
- 0 to {MAX_NEW_LESSONS} lessons. Write none rather than a vague or obvious one.
- Each lesson is one imperative sentence under {MAX_LESSON_CHARS} characters, concrete enough to act on.
- Only use what the digest shows. Good sources: a problem and what fixed it, an avoidable step, a step that \
enlarged the context a lot for little benefit.
- Do not tell the agent to skip testing or verification.
- Do not repeat a lesson the agent already had.
- "scope" is "general" if the lesson helps with any web app, "specific" if it only helps with a certain kind of feature.
- "tags" are 2 to 5 keywords a future task description would contain if the lesson applies to it.

Respond with exactly this and nothing else:

<lessons>
[{{"text": "...", "scope": "general" or "specific", "tags": ["...", "..."]}}]
</lessons>"""


def parse_lessons(text: str) -> List[Dict[str, Any]]:
    """Read the lesson writer's reply. Invalid entries are dropped; an unreadable reply raises ValueError."""
    m = LESSONS_RE.search(text)
    if not m:
        raise ValueError("no <lessons> block in the reply")
    try:
        items = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", m.group(1)))
    except json.JSONDecodeError as e:
        raise ValueError(f"<lessons> is not valid JSON: {e}")
    if not isinstance(items, list):
        raise ValueError("<lessons> is not a JSON list")

    lessons = []
    for item in items:
        body = item.get("text") if isinstance(item, dict) else None
        if not isinstance(body, str) or not 0 < len(body.strip()) <= MAX_LESSON_CHARS:
            continue
        tags = item.get("tags")
        lessons.append({
            "text": body.strip(),
            "scope": "general" if item.get("scope") == "general" else "specific",
            "tags": [t for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
        })
    return lessons[:MAX_NEW_LESSONS]


# ---------------------------------------------------------------------------- one run


class Memory:
    """Memory of one run: retrieve() before it, learn() after it."""

    def __init__(self, config: Dict[str, Any], instruction: str):
        self.store = MemoryStore(config.get("store") or DEFAULT_STORE)
        self.can_learn = bool(config.get("learn", True))
        self.instruction = instruction
        self.lessons = self.store.retrieve(instruction, int(config.get("top_k", 5)))

    @staticmethod
    def enabled(config: Dict[str, Any]) -> bool:
        return bool((config.get("memory") or {}).get("enabled", False))

    def event_data(self) -> Dict[str, Any]:
        return {"query": _clip(self.instruction, 200), "lessons": self.lessons}

    def prompt_block(self) -> str:
        if not self.lessons:
            return ""
        return ("\n## Lessons from previous runs\n\n"
                "Hints learned on earlier projects. Apply the ones that fit; the instruction and the tests "
                "always take precedence.\n\n"
                + "\n".join(f"- {x['text']}" for x in self.lessons) + "\n")

    def learn(self, working_dir: Path, llm: LanguageModel, events: EventLog, logger: Logger) -> Dict[str, Any]:
        """Extract and store lessons; returns the usage of the extra LLM call. Never raises: the app is
        already built, so a failure here must not turn the run into a failed one."""
        if not self.can_learn:
            return {}
        before = llm.usage.snapshot()
        try:
            digest = build_digest(self.instruction, EventLog.read(working_dir, run_id=events.run_id))
            had = "\n".join(f"- {x['text']}" for x in self.lessons) or "(none)"
            text = llm.generate([
                {"role": "system", "content": LESSON_WRITER_PROMPT},
                {"role": "user", "content": f"{digest}\n\n## Lessons the agent already had\n{had}"},
            ])
            # Same event as any other LLM call, so the dashboard's cost total includes it.
            events.emit("llm_response", role="memory", data={
                "turn": 1, "text": text, "is_tool_call": False, "is_termination": False, "usage": llm.usage.last})
            added = self.store.add(parse_lessons(text), source=Path(working_dir).resolve().name)
            events.emit("memory_stored", role="memory", data={"lessons": added})
            logger.log(f"Memory: stored {len(added)} new lesson(s) in {self.store.path}")
        except Exception as e:
            logger.log_warning(f"Memory: no lessons stored: {e}")

        usage = llm.usage.diff(before)
        if usage["calls"]:
            append_usage(working_dir, {**usage, "role": "memory", "log": "memory", "turns": 1, "terminated": True})
        return usage
