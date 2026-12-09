#!/usr/bin/env python3
"""
Score an app the agent built (visible + hidden tests), without running the agent.

    python experiments/evaluate_dir.py targets/kanban            # task name = folder name
    python experiments/evaluate_dir.py experiments/runs/x kanban # explicit task name
    python experiments/evaluate_dir.py experiments/runs/x --update-results   # also rewrite the run's row in results.*

Prints pass/fail counts and the names of failing hidden tests.
"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "experiments"))
from run_experiments import evaluate, collect_metrics, CSV_FIELDS  # noqa: E402
import csv


def update_results(run_name: str, res: dict, note: str):
    """Replace the test counts of one row in results.jsonl and rebuild results.csv."""
    rdir = ROOT / "experiments" / "results"
    jl = rdir / "results.jsonl"
    rows = [json.loads(l) for l in jl.read_text().splitlines() if l.strip()]
    hit = [r for r in rows if r.get("run_name") == run_name]
    if not hit:
        print(f"no row named {run_name} in results.jsonl"); return
    r = hit[-1]
    r.update(res); r["status"] = "done"; r["notes"] = (r.get("notes") or "") + note
    jl.write_text("".join(json.dumps(x) + "\n" for x in rows))
    with open(rdir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS); w.writeheader()
        for x in rows: w.writerow({k: x.get(k, "") for k in CSV_FIELDS})
    print(f"updated {run_name}: hidden {res['hidden_passed']}/{res['hidden_failed']}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    update = "--update-results" in sys.argv
    if not args:
        print(__doc__); sys.exit(1)
    run_dir = Path(args[0]).resolve()
    task = args[1] if len(args) > 1 else run_dir.name.split("__")[0]
    hidden = ROOT / "experiments" / "hidden_tests" / task
    res = evaluate(run_dir, hidden if hidden.exists() else None, 300, print)
    print(json.dumps(res, indent=2))
    if update:
        update_results(run_dir.name, res, "re-evaluated by evaluate_dir.py; ")
    # list failing hidden tests from the reports evaluate() left behind
    for name in ("pw_report_visible.json", "pw_report_hidden.json", "jest_report_visible.json", "jest_report_hidden.json"):
        p = run_dir / ".waa" / name
        if not p.exists():
            continue
        data = json.loads(p.read_text())
        if name.startswith("pw"):
            def walk(suite, acc):
                for s in suite.get("suites", []): walk(s, acc)
                for sp in suite.get("specs", []):
                    for t in sp.get("tests", []):
                        if t.get("status") not in ("expected", "skipped"):
                            acc.append(f"[ui] {sp.get('file')} › {sp.get('title')}")
            acc = []; [walk(s, acc) for s in data.get("suites", [])]
        else:
            acc = [f"[api] {Path(r['name']).name} › {a['fullName']}" for r in data.get("testResults", [])
                   for a in r.get("assertionResults", []) if a.get("status") != "passed"]
        for line in acc: print("FAIL", line)
    m = collect_metrics(run_dir)
    print(f"agent usage: calls={m['llm_calls']} tokens={m['total_tokens']} cost~${m['cost_usd']} rejects={m['review_rejects']}/{m['review_rounds']}")


if __name__ == "__main__":
    main()
