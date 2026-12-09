"""
Requirement-coverage metric (secondary metric, in the style of Donato et al. 2026).

Hidden tests tell us whether behaviour is exactly right; coverage tells us how much of the
specification an agent *attempted*. A team that decomposes the spec may cover more requirements
even when the test score ties. The judge reads code, so it is weaker evidence than a test:
report it next to the test score, never instead of it.

Two steps, both using the course Bedrock model (set AWS_BEARER_TOKEN_BEDROCK):

  # 1. once per task: turn the instruction into an atomic requirement list (review it, commit it)
  python experiments/coverage.py extract shop_ops

  # 2. per run: judge each requirement against the run's source files
  python experiments/coverage.py judge experiments/runs/shop_ops__team__r1 [--update-results]
  python experiments/coverage.py judge-all shop_ops [--update-results]      # every run dir of a task

Outputs: experiments/requirements/<task>.json, <run>/.waa/coverage.json, and with
--update-results the columns req_total / req_implemented / req_partial in results.*.
"""
import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from waa.llm import BedrockLanguageModel  # noqa: E402

REQ_DIR = ROOT / "experiments" / "requirements"
MODEL = os.environ.get("WAA_JUDGE_MODEL", "us.anthropic.claude-sonnet-4-6")
SOURCE_GLOBS = ["*.js", "public/**/*.js", "public/**/*.html", "public/**/*.css", "src/**/*.js", "routes/**/*.js",
                "lib/**/*.js", "data/**/*.js", "package.json"]
SKIP_PARTS = {"node_modules", "tests", "test", ".waa", "playwright-report", "test-results", "jest.config.js", "playwright.config.js"}


def llm(max_tokens: int = 16000) -> BedrockLanguageModel:
    m = BedrockLanguageModel(model_name=MODEL)
    m.max_tokens = max_tokens
    m.stop_sequences = []
    m.temperature = 0.0
    return m


def json_block(text: str) -> Any:
    m = re.search(r"```json\s*(.*?)```", text, re.S) or re.search(r"(\[.*\]|\{.*\})", text, re.S)
    return json.loads(m.group(1) if m else text)


# ---------------------------------------------------------------- extract
EXTRACT_PROMPT = """Below is the specification of a web application. Turn it into a flat list of ATOMIC, CHECKABLE requirements.

Rules:
- One observable behaviour per item (a route + status code + body rule, a UI element + its content/format, a computation rule, an authorization rule, an ordering rule, an error precedence rule).
- Keep the spec's exact values (status codes, field names, selectors, formats, thresholds). Do not invent requirements.
- Skip pure advice ("read everything first") and tooling notes; keep everything a test could check.
- Aim for completeness over brevity: a long spec should give 40-120 items.
- Group by the spec's own sections; give each item an id like "3.2".

Output ONLY a JSON array: [{"id": "1.1", "section": "Products", "text": "..."}, ...]

# Specification

"""


def extract(task: str):
    ins = (ROOT / "targets" / task / ".waa" / "instruction.md").read_text(encoding="utf-8")
    text = llm().generate([{"role": "user", "content": EXTRACT_PROMPT + ins}])
    reqs = json_block(text)
    REQ_DIR.mkdir(parents=True, exist_ok=True)
    out = REQ_DIR / f"{task}.json"
    out.write_text(json.dumps(reqs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(reqs)} requirements -> {out}")


# ---------------------------------------------------------------- judge
JUDGE_PROMPT = """You are auditing whether an implementation covers a specification. You get (1) a numbered requirement list and (2) the implementation's source files. For EACH requirement decide:

- "implemented": the code clearly attempts this behaviour and matches the stated values (status code, field, format, threshold...). Point to the evidence (file and a short quote or line).
- "partial": attempted but visibly incomplete or deviating (wrong code/format/threshold, missing a branch).
- "missing": nothing in the code addresses it.

Be literal: a route that exists but returns a different status code is "partial"; a format that differs ("0.600" where ".600" is required) is "partial". Do not run anything; judge from the code only. Do not reward comments or TODOs.

Output ONLY a JSON array with one object per requirement, in the same order:
[{"id": "1.1", "verdict": "implemented" | "partial" | "missing", "evidence": "file.js: short quote"}, ...]

# Requirements

{REQS}

# Source files

{SOURCES}
"""


def collect_sources(run_dir: Path, max_chars: int = 180_000) -> str:
    seen, parts, total = set(), [], 0
    for g in SOURCE_GLOBS:
        for p in sorted(run_dir.glob(g)):
            if not p.is_file() or p in seen or any(part in SKIP_PARTS for part in p.relative_to(run_dir).parts):
                continue
            seen.add(p)
            body = p.read_text(encoding="utf-8", errors="replace")
            if p.name.endswith(".json") and len(body) > 4000:
                body = body[:4000] + "\n... [truncated]"
            chunk = f"\n\n===== {p.relative_to(run_dir)} =====\n{body}"
            if total + len(chunk) > max_chars:
                parts.append(f"\n\n===== {p.relative_to(run_dir)} ===== [omitted: source budget exceeded]")
                continue
            parts.append(chunk); total += len(chunk)
    return "".join(parts)


def judge(run_dir: Path, task: str = None) -> Dict[str, Any]:
    run_dir = run_dir.resolve()
    task = task or run_dir.name.split("__")[0]
    req_path = REQ_DIR / f"{task}.json"
    if not req_path.exists():
        raise SystemExit(f"no requirement list for {task}; run: python experiments/coverage.py extract {task}")
    reqs = json.loads(req_path.read_text(encoding="utf-8"))
    req_text = "\n".join(f"{r['id']} [{r.get('section','')}] {r['text']}" for r in reqs)
    prompt = JUDGE_PROMPT.replace("{REQS}", req_text).replace("{SOURCES}", collect_sources(run_dir))
    m = llm()
    text = m.generate([{"role": "user", "content": prompt}])
    verdicts = json_block(text)
    by_id = {str(v.get("id")): v for v in verdicts if isinstance(v, dict)}
    rows = []
    for r in reqs:
        v = by_id.get(str(r["id"]), {})
        verdict = v.get("verdict", "missing")
        if verdict not in ("implemented", "partial", "missing"):
            verdict = "partial"
        rows.append({"id": r["id"], "section": r.get("section", ""), "text": r["text"], "verdict": verdict, "evidence": v.get("evidence", "")})
    counts = {k: sum(1 for x in rows if x["verdict"] == k) for k in ("implemented", "partial", "missing")}
    out = {"task": task, "run": run_dir.name, "judge_model": MODEL, "total": len(rows), **counts,
           "coverage": round(counts["implemented"] / max(1, len(rows)), 4),
           "coverage_lenient": round((counts["implemented"] + 0.5 * counts["partial"]) / max(1, len(rows)), 4),
           "judge_usage": m.usage.snapshot(), "items": rows}
    (run_dir / ".waa" / "coverage.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{run_dir.name}: implemented {counts['implemented']}/{len(rows)}, partial {counts['partial']}, missing {counts['missing']}  (judge cost ~${out['judge_usage'].get('cost_usd')})")
    return out


def update_results(run_name: str, cov: Dict[str, Any]):
    from experiments.run_experiments import CSV_FIELDS  # noqa
    rdir = ROOT / "experiments" / "results"
    jl = rdir / "results.jsonl"
    rows = [json.loads(l) for l in jl.read_text().splitlines() if l.strip()]
    hit = [r for r in rows if r.get("run_name") == run_name]
    if not hit:
        print(f"  (no row named {run_name} in results.jsonl)"); return
    r = hit[-1]
    r.update({"req_total": cov["total"], "req_implemented": cov["implemented"], "req_partial": cov["partial"]})
    jl.write_text("".join(json.dumps(x) + "\n" for x in rows))
    fields = list(CSV_FIELDS)
    for k in ("req_total", "req_implemented", "req_partial"):
        if k not in fields:
            fields.append(k)
    with open(rdir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for x in rows:
            w.writerow({k: x.get(k, "") for k in fields})


def main(argv: List[str]):
    if not argv or argv[0] not in ("extract", "judge", "judge-all"):
        print(__doc__); sys.exit(1)
    update = "--update-results" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    if argv[0] == "extract":
        extract(args[0])
    elif argv[0] == "judge":
        cov = judge(Path(args[0]), args[1] if len(args) > 1 else None)
        if update:
            update_results(Path(args[0]).name, cov)
    else:
        task = args[0]
        for d in sorted((ROOT / "experiments" / "runs").glob(f"{task}__*")):
            if (d / ".waa" / "usage.json").exists():
                try:
                    cov = judge(d, task)
                    if update:
                        update_results(d.name, cov)
                except Exception as e:
                    print(f"{d.name}: judge failed: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
