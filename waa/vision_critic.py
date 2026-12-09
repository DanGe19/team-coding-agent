"""
Visual critic for the vision loop: a vision model reviews the screenshots of waa.vision.capture.

    critique(capture, spec, llm) -> {"verdict": "pass" | "fail" | "error", "issues": [...], ...}

A model that reads the specification first tends to "see" what the specification says: in early
tries it reported column headings that were hidden and row tints that were removed. So the review
of one view is split in three small steps, and the step that looks at the pixels never learns
what the page is supposed to show:

    ask    text only     specification -> neutral inspection questions for this view (cached)
    look   images only   screenshots + questions -> notes: layout, text, colour, state, problems, answers
    judge  text only     specification + notes + probe findings -> verdict and issues

The coding agent receives only the judge's text. Everything runs at temperature 0.
"""
import json
import os
import re
from typing import Any, Dict, List, Optional

from .vision import Capture, Shot
from .vision_probe import format_findings

CRITIC_MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
SEVERITIES = ("high", "medium", "low")
MAX_QUESTIONS = 8
MAX_TOKENS = {"ask": 900, "look": 3000, "judge": 2500}

ASK_SYSTEM = """You prepare the visual inspection of one view of a web application. You are given the \
specification the app was built from and a short description of the view and of the data on it. Write the \
questions an inspector should answer by looking at screenshots of this view, so that a reviewer can tell \
whether the page looks the way the specification says.

Rules
- The inspector has never seen the specification and must not learn from a question what the right answer is. \
Ask what is there, not whether the expected thing is there. Write "What text is shown at the top of each column \
of the grid?", not "Do the columns show the room names?". Write "What background colours do the table rows have, \
from the first row to the last, and where do they change?", not "Are the first six rows tinted green?".
- Cover what the specification says about the look of this view: which elements, labels and legends are present \
and where; colours tied to a state or category; which item looks selected or highlighted; whether items line up \
with a grid or scale; whether items overlap; whether everything fits in the window.
- Do not ask about behaviour, the API, or whether numbers and texts have the correct values.
- The inspector sees only pixels in a still screenshot: no ids, classes or attributes, no hovering or clicking. \
Name things by what they look like or where they are.
- For items placed on a grid or scale, ask which labelled line or label each item starts and ends at, not \
whether it is "exactly aligned".
- At most 8 questions, the most important first.

Answer with a JSON array of strings and nothing else."""

LOOK_SYSTEM = """You describe screenshots of a web page for a reviewer who cannot see them. You do not know \
what the page is supposed to look like, so report only what is actually visible. Never guess what a blank or \
unlabelled area is meant to contain: say that it is blank or unlabelled."""

LOOK_TASK = """For each screenshot write notes under these headings.
LAYOUT: the regions of the page, top to bottom and left to right. Say where there are empty bands or blank areas.
TEXT: the headings, labels, column headers and button captions you can read, region by region in reading order. \
For a long table give the header row, the first three rows and the number of rows.
COLOUR: for each region and each group of rows or items: background colour, text colour, coloured borders, and \
lines or separators with their place (for example "a green line under the 6th row"). Say so explicitly when all \
rows or items look the same.
STATE: which buttons, tabs or items look selected, highlighted or disabled.
PROBLEMS: anything that looks broken: overlapping elements, cut-off or unreadable text, content running off the \
edge, misaligned items, blank areas where content seems to be missing. Write "none seen" if there is nothing.
Be literal and specific. At most 200 words per screenshot."""

LOOK_QUESTIONS = """Then, under the heading ANSWERS, answer each numbered question from what is visible in the \
screenshots. Quote text exactly as shown. If the screenshots do not show it, write "cannot tell"."""

JUDGE_SYSTEM = """You are the visual reviewer of a web application that was built from a written specification. \
You do not see the app yourself. You are given:
- the specification;
- notes from an inspector who looked at screenshots of one view and answered inspection questions. The \
inspector did not know the specification or what the page is for;
- measurements taken in the same browser page (overlap, cut-off text, sideways overflow, unreadable text, page \
errors), when available.
Decide whether the view has visual defects: things a user would see that are broken, or that contradict what \
the specification says about how the page looks and is laid out.

How to review
1. From the specification, pick the requirements about how THIS view looks: elements and labels that must be \
present and where, colours tied to a state or category, highlighted or active states, alignment to a grid or \
scale, things that must not overlap, widths the page must work at. At most 8, the most visible first. Skip \
requirements about behaviour, the API, or which values and texts are correct.
2. For each one decide from the notes and the measurements: "yes" (they show it is satisfied), "no" (they show \
it is violated) or "unclear".
3. Add anything broken that the PROBLEMS notes or the measurements report, whatever the specification says.
4. Report an issue for every "no" and for everything from step 3. An "unclear" check is never an issue.

Reading the notes
- The inspector reported what is really visible. When the specification requires a label, heading, legend or \
other element in a part of the page that the notes describe, and neither the notes nor the answers mention it, \
it is missing: "no".
- "Cannot tell" or "not shown in the screenshots" means the inspector could not see that part: "unclear". The \
same holds for anything that may lie in a part of the page the screenshots did not cover (see Coverage).
- The inspector sees reliably: which texts, labels and controls are present; blank areas; clearly different \
colours (red against green, dark against light); how the page is arranged (side by side or stacked, something \
far from where it belongs); overlap, cut-off and unreadable text.
- The inspector does not see reliably: faint background tints and similar shades; whether a control looks \
disabled; exact counts and row numbers; exact sizes and positions. A position read from a grid or scale can be \
off by a whole labelled step. When the only evidence for a problem is of this kind, it is "unclear", or at most \
a medium issue, never high.
- The inspector names colours loosely ("orange" for amber, "blue" for navy). Only a clearly different colour counts.

What counts as a defect
- Elements that overlap or cover each other, so that text or controls cannot be read or used.
- Content that is cut off, runs outside its box, or runs off the side of the page at the given width.
- Text that cannot be read, for example the same or nearly the same colour as its background.
- A part of the page that the specification requires and that is blank, missing or visibly not drawn, such as an \
empty board, missing labels or headings, or a list without the items described in the data.
- Colours, positions, sizes, alignment or states that contradict the specification: a colour the specification \
assigns to a state, an element it says is highlighted, items it says must not overlap, elements that must line \
up with a grid or a scale.
- A layout that falls apart at the given width when the specification says the page must work at that width.

What does not count
- Taste. If the specification does not require it and nothing is broken, it is not a defect.
- Behaviour that a still picture cannot show, such as whether a button works.
- Which text or number appears in a cell or field, its format, and the default values of form fields. \
Functional tests check those; you review how the page looks.
- A tall page given as several screenshots, top to bottom, or a table that continues in the next screenshot.
- Areas that are empty because the described data leaves them empty.

Severity
- high: a user would call the page broken, or it clearly contradicts an explicit requirement of the \
specification. Report high only when a note, an answer or a measurement shows it.
- medium: noticeable, but the page is usable and no explicit requirement is broken.
- low: cosmetic.

Measurements are exact. When a measurement reports an overlap, cut-off or hidden text, sideways overflow, \
unreadable text or a page error, treat it as real and judge its severity by how much it harms the page. When \
no measurement of a kind is listed, do not invent one.

Answer with one JSON object and nothing else:
{"checks": [{"requirement": "<short paraphrase of the specification>", "met": "yes" or "no" or "unclear", \
"evidence": "<the note, answer or measurement you rely on>"}],
 "issues": [{"severity": "high" or "medium" or "low", "selector": "<CSS selector or short name of the element>", \
"what": "<what is wrong and where it is seen: view and width>", "how_to_fix": "<a concrete change to the CSS, \
HTML or JS>"}],
 "verdict": "pass" or "fail"}
"verdict" is "fail" exactly when at least one issue is high. If nothing is wrong, "issues" is []."""

NO_FINDINGS = "No overlap, sideways overflow, cut-off text, unreadable text or page error was measured on this view."
NO_PROBE = "No measurements were taken for this review; judge from the inspector's notes."
NO_NOTES = "No screenshots were inspected for this review; judge from the measurements."

# Everything that decides how the critic behaves; a results file records its hash.
PROMPTS = ASK_SYSTEM + LOOK_SYSTEM + LOOK_TASK + LOOK_QUESTIONS + JUDGE_SYSTEM


def _strip_fences(text: str) -> str:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    return raw


def parse_questions(text: str) -> List[str]:
    raw = _strip_fences(text)
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("no JSON array in the reply")
    try:
        data = json.loads(raw[start:end + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"reply is not valid JSON: {e}")
    if not isinstance(data, list) or not data or not all(isinstance(q, str) and q.strip() for q in data):
        raise ValueError("reply must be a JSON array of non-empty strings, with at least one question")
    return [q.strip() for q in data][:MAX_QUESTIONS]


def parse_verdict(text: str) -> Dict[str, Any]:
    """Strict parse of the judge's reply. Raises ValueError when it is not the JSON we asked for."""
    raw = _strip_fences(text)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the reply")
    try:
        data = json.loads(raw[start:end + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"reply is not valid JSON: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("issues"), list):
        raise ValueError('reply must be an object with an "issues" list')
    issues = []
    for item in data["issues"]:
        if not isinstance(item, dict) or not str(item.get("what", "")).strip():
            raise ValueError('every issue needs a "what"')
        severity = str(item.get("severity", "")).lower().strip()
        if severity not in SEVERITIES:
            raise ValueError(f"unknown severity {item.get('severity')!r}")
        issues.append({"severity": severity, "selector": str(item.get("selector", "")).strip(),
                       "what": str(item["what"]).strip(), "how_to_fix": str(item.get("how_to_fix", "")).strip()})
    checks = [c for c in data.get("checks") or [] if isinstance(c, dict)]
    # The verdict follows from the issues, whatever the model wrote in the field.
    return {"verdict": "fail" if any(i["severity"] == "high" for i in issues) else "pass", "issues": issues,
            "checks": checks}


def _generate(llm, messages: List[Dict[str, Any]], step: str) -> str:
    old = getattr(llm, "max_tokens", None)
    if old is not None:
        llm.max_tokens = MAX_TOKENS[step]
    try:
        return llm.generate(messages) or ""
    finally:
        if old is not None:
            llm.max_tokens = old


def _with_retry(llm, messages: List[Dict[str, Any]], step: str, parse):
    """One retry when the reply cannot be parsed. Returns (parsed or None, error or None, last reply)."""
    error, reply = None, ""
    for _ in range(2):
        reply = _generate(llm, messages, step)
        try:
            return parse(reply), None, reply
        except ValueError as e:
            error = str(e)
            messages = messages + [
                {"role": "assistant", "content": reply or "(empty)"},
                {"role": "user", "content": f"That could not be used ({error}). Answer again with only the JSON "
                                            "described in your instructions."}]
    return None, error, reply


def coverage(shots: List[Shot]) -> str:
    """One sentence when the screenshots do not reach the bottom of the page; empty otherwise."""
    parts = []
    for width in sorted({s.width for s in shots}, reverse=True):
        last = max((s for s in shots if s.width == width), key=lambda s: s.tile)
        if last.y + last.height < last.page_height - 8:
            parts.append(f"at {width}px the page is {last.page_height}px tall and only the top "
                         f"{last.y + last.height}px were captured")
    return ("Coverage: " + "; ".join(parts) + ".") if parts else ""


def _view_header(view: Dict[str, Any]) -> str:
    lines = [f"View \"{view['name']}\" (page {view.get('path', '/')})."]
    if view.get("actions"):
        lines.append("Shown after these steps on the page: " + json.dumps(view["actions"]))
    if view.get("widths"):
        lines.append("Window widths: " + ", ".join(f"{w}px" for w in view["widths"]) + ".")
    if view.get("seeded"):
        lines.append("Data on the page: " + view["seeded"])
    return "\n".join(lines)


def ask(view: Dict[str, Any], spec: str, llm) -> List[str]:
    """Neutral inspection questions for one view. Empty list when the model's reply is unusable."""
    messages = [{"role": "system", "content": ASK_SYSTEM},
                {"role": "user", "content": "# Specification\n\n" + spec.strip() + "\n\n# View to inspect\n\n"
                                            + _view_header(view) + "\n\nWrite the questions now."}]
    questions, _, _ = _with_retry(llm, messages, "ask", parse_questions)
    return questions or []


def look(shots: List[Shot], questions: List[str], llm) -> str:
    """Notes about the screenshots, written without the specification."""
    content: List[Dict[str, Any]] = []
    for n, s in enumerate(shots, 1):
        content.append({"text": f"Screenshot {n}: a {s.width}px wide window, part {s.tile} of {s.tiles} of the "
                                "page from top to bottom."})
        content.append({"image_path": s.path})
    task = LOOK_TASK
    cut = coverage(shots)
    if cut:
        task += "\n\n" + cut + " Do not report content as missing when it may be in the part that is not shown."
    if questions:
        task += "\n\n" + LOOK_QUESTIONS + "\n" + "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
    content.append({"text": task})
    return _generate(llm, [{"role": "system", "content": LOOK_SYSTEM}, {"role": "user", "content": content}], "look")


def judge(view: Dict[str, Any], spec: str, notes: Optional[str], findings: Optional[str], llm, cut: str = ""):
    """Verdict for one view from text only. notes/findings are None when that input is switched off.
    cut: the coverage() sentence when the screenshots stop above the bottom of the page."""
    if findings is None:
        measured = NO_PROBE
    else:
        measured = findings or NO_FINDINGS
    user = ("# Specification the app was built from\n\n" + spec.strip()
            + "\n\n# View under review\n\n" + _view_header(view)
            + "\n\n# Inspector's notes (written from the screenshots, without the specification)\n\n"
            + (notes.strip() if notes else NO_NOTES)
            + (("\n\n" + cut) if cut else "")
            + "\n\n# Measurements from the page\n\n" + measured
            + "\n\nReview this view now. Answer with the JSON object only.")
    messages = [{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}]
    return _with_retry(llm, messages, "judge", parse_verdict)


def critique(cap: Capture, spec: str, llm, *, use_images: bool = True, use_probe: bool = True,
             only_views: Optional[List[str]] = None,
             questions: Optional[Dict[str, List[str]]] = None) -> Dict[str, Any]:
    """Review a capture, one view at a time (all widths and tiles of a view together).

    Returns {"verdict", "issues", "views", "usage"}. Each issue is {severity, selector, what, how_to_fix, view}.
    "fail" means at least one high issue. A view whose judge reply cannot be parsed after one retry counts
    as "error" and contributes no issues.

    questions: optional cache {view name: [question, ...]}; missing views are asked for and added, so the
    caller can keep it between rounds of the same run.
    """
    before = llm.usage.snapshot() if hasattr(llm, "usage") else {}
    cache = questions if questions is not None else {}
    issues: List[Dict[str, Any]] = []
    per_view: List[Dict[str, Any]] = []
    for view in cap.views:
        name = view["name"]
        if only_views and name not in only_views:
            continue
        shots = [s for s in cap.shots if s.view == name]
        notes = None
        if use_images and shots:
            if name not in cache:
                cache[name] = ask(view, spec, llm)
            notes = look(shots, cache[name], llm)
        findings = None
        if use_probe:
            findings = format_findings([f for f in cap.findings if f.get("view") == name])
            problems = [p for p in cap.problems if p.startswith(name)]
            if problems:
                findings = (findings + "\n" if findings else "") + "Capture problems: " + "; ".join(problems)
        entry = {"view": name, "questions": cache.get(name, []) if notes is not None else [], "notes": notes or ""}
        if notes is None and not findings:
            # Neither notes nor measurements: there is nothing to judge, so no call is made.
            entry.update(verdict="pass", issues=[], checks=[], skipped=True)
            per_view.append(entry)
            continue
        result, error, reply = judge(view, spec, notes, findings, llm, coverage(shots) if notes is not None else "")
        if result is None:
            entry.update(verdict="error", issues=[], checks=[], error=error, reply=reply[:500])
        else:
            for issue in result["issues"]:
                issue["view"] = name
            issues.extend(result["issues"])
            entry.update(verdict=result["verdict"], issues=result["issues"], checks=result["checks"])
        per_view.append(entry)
    if any(v["verdict"] == "fail" for v in per_view):
        verdict = "fail"
    elif per_view and all(v["verdict"] == "error" for v in per_view):
        verdict = "error"
    else:
        verdict = "pass"
    usage = llm.usage.diff(before) if hasattr(llm, "usage") else {}
    return {"verdict": verdict, "issues": issues, "views": per_view, "usage": usage}


def make_critic_llm(config: Dict[str, Any]):
    """The critic's own model client, so its tokens are counted apart from the coding agent's."""
    from .llm import AnthropicLanguageModel, BedrockLanguageModel, MockLanguageModel
    vision = config.get("vision") or {}
    llm_type = config.get("llm_type", "mock")
    if llm_type == "mock":
        return MockLanguageModel(responses=vision.get("mock_responses") or ['{"verdict": "pass", "issues": []}'])
    if llm_type == "anthropic":     # the Claude API, same model (see waa/llm.py)
        return AnthropicLanguageModel(model_name=vision.get("model") or CRITIC_MODEL, pricing=vision.get("pricing"))
    return BedrockLanguageModel(model_name=vision.get("model") or CRITIC_MODEL,
                                api_key=config.get("api_key", os.getenv("AWS_BEARER_TOKEN_BEDROCK")),
                                pricing=vision.get("pricing"))
