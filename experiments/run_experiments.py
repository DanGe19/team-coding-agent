#!/usr/bin/env python3
"""
Batch experiment runner for the WAA ablation study.

    python experiments/run_experiments.py \
        --targets chat_room tetris \
        --settings baseline team \
        --repeats 3

For every (target, setting, repeat) it:
  1. copies targets/<target> (clean: no node_modules, no .waa outputs) to
     experiments/runs/<target>__<setting>__r<k>/
  2. patches .waa/config.json with the feature flags of <setting>
  3. runs `waa` there (subprocess, with a timeout)
  4. runs the visible tests and, if experiments/hidden_tests/<target>/ exists,
     the hidden tests the agent never saw
  5. reads .waa/usage.json / events.jsonl / team_summary.json
  6. appends one row to experiments/results/results.csv (+ .jsonl)

Re-running skips rows that already exist (resume after a crash).
Use --dry-run to exercise the pipeline with the mock LLM (no API calls, no tests).

Settings → config patches live in SETTINGS below; add new features there.
"""
import argparse
import csv
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from waa.events import EventLog  # noqa: E402

# --------------------------------------------------------------------- settings

# Each setting is a dict of config patches. Keys with dots are nested
# ("team.enabled" -> config["team"]["enabled"]). Everything not mentioned is
# left as in the target's own config.json.
SONNET = "us.anthropic.claude-sonnet-4-6"
HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"

SETTINGS: Dict[str, Dict[str, Any]] = {
    "baseline": {"team.enabled": False, "vision.enabled": False, "memory.enabled": False},
    # Donato-et-al-style "LLM-only" baseline: one call, whole project, no tools, no iteration
    "oneshot":  {"team.enabled": False, "vision.enabled": False, "memory.enabled": False, "mode": "oneshot"},
    # cost-matched arms: weaker coder, with/without a stronger reviewer
    "baseline_haiku": {"team.enabled": False, "vision.enabled": False, "memory.enabled": False, "model": HAIKU},
    "team_haiku":     {"team.enabled": True, "vision.enabled": False, "memory.enabled": False, "model": HAIKU},
    "team_mixed":     {"team.enabled": True, "vision.enabled": False, "memory.enabled": False, "model": SONNET,
                       "team.coder_model": HAIKU, "team.planner_model": SONNET, "team.reviewer_model": SONNET},
    # reviewer v2: checks spec rules itself (http.request + reading the UI code), evidence per check,
    # no verdict => REJECT instead of APPROVE
    "team_v2":        {"team.enabled": True, "vision.enabled": False, "memory.enabled": False, "team.reviewer_version": 2},
    "team_haiku_v2":  {"team.enabled": True, "vision.enabled": False, "memory.enabled": False, "model": HAIKU, "team.reviewer_version": 2},
    "team_mixed_v2":  {"team.enabled": True, "vision.enabled": False, "memory.enabled": False, "model": SONNET, "team.reviewer_version": 2,
                       "team.coder_model": HAIKU, "team.planner_model": SONNET, "team.reviewer_model": SONNET},
    "team":     {"team.enabled": True,  "vision.enabled": False, "memory.enabled": False},
    "vision":   {"team.enabled": False, "vision.enabled": True,  "memory.enabled": False},
    # vision gate on the weaker model: compare with baseline_haiku
    "vision_haiku": {"team.enabled": False, "vision.enabled": True, "memory.enabled": False, "model": HAIKU},
    "memory":   {"team.enabled": False, "vision.enabled": False, "memory.enabled": True},
    "all":      {"team.enabled": True,  "vision.enabled": True,  "memory.enabled": True},
}

# Files/dirs never copied from a target (outputs of previous runs, deps).
EXCLUDE = {"node_modules", "agent.log", "server.log", "todo.json", "usage.json",
           "events.jsonl", "team_summary.json", "logs", "test-results", "playwright-report",
           "vision.json", "shots"}

CSV_FIELDS = [
    "run_name", "target", "setting", "repeat", "started", "status",
    "wall_sec", "agent_exit_code",
    "visible_passed", "visible_failed", "hidden_passed", "hidden_failed",
    "visual_passed", "visual_failed",          # hidden visual oracles (tests/hidden/visual/), counted apart
    # cost_usd is the list price of the tokens without prompt caching, so runs made with and without the
    # cache compare; billed_cost_usd is what the run cost with the cache discount (the same when no cache
    # was used); cache_read_tokens is the part of input_tokens that came from the cache
    "models", "llm_calls", "input_tokens", "output_tokens", "total_tokens", "cost_usd",
    "cache_read_tokens", "billed_cost_usd",
    "tool_calls", "tool_errors", "plan_tasks", "review_rejects", "review_rounds",
    "turns", "hit_turn_limit",
    # vision gate (blank when vision is off): did it run, how often it sent the agent back, high issues
    # in its first review, its last verdict, and the critic's share of cost_usd
    "gate_fired", "vision_rounds", "vision_issues", "vision_verdict", "vision_cost_usd",
    "notes",
]


# ------------------------------------------------------------------ utilities

# Where model calls go, and the environment variable that holds that service's key.
BACKEND_KEYS = {"bedrock": "AWS_BEARER_TOKEN_BEDROCK", "anthropic": "WAA_ANTHROPIC_API_KEY"}


def set_backend(cfg: Dict[str, Any], backend: str, dry_run: bool = False):
    """Send a run's model calls (agent, team roles and the vision critic) to the chosen service.

    Task configs say "bedrock"; "anthropic" switches the run to the Claude API with the same model.
    A dry run keeps its scripted mock model.
    """
    if dry_run or backend == "bedrock":
        return
    if backend not in BACKEND_KEYS:
        raise ValueError(f"unknown backend {backend!r}")
    cfg["llm_type"] = backend


def set_nested(cfg: Dict[str, Any], dotted: str, value: Any):
    parts = dotted.split(".")
    cur = cfg
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
        if not isinstance(cur, dict):
            raise ValueError(f"config key {dotted}: {p} is not an object")
    cur[parts[-1]] = value


def copy_target(src: Path, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)

    def ignore(dir_, names):
        return [n for n in names if n in EXCLUDE]

    shutil.copytree(src, dst, ignore=ignore)


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def kill_servers():
    subprocess.run(["pkill", "-f", "node.*index.js"], capture_output=True)
    time.sleep(0.5)


# ---------------------------------------------------------------- test running

def ensure_test_deps(run_dir: Path, need_ui: bool, need_api: bool, log) -> None:
    pkg = run_dir / "package.json"
    if not pkg.exists():
        return
    try:
        p = json.loads(pkg.read_text())
    except Exception:
        return
    dev = p.get("devDependencies", {})
    missing = []
    if need_ui and "@playwright/test" not in dev:
        missing.append("@playwright/test@^1.40.0")
    if need_api and ("jest" not in dev or "supertest" not in dev):
        missing += ["jest@^29.7.0", "supertest@^6.3.3"]
    if missing:
        log(f"installing missing test deps: {missing}")
        subprocess.run(["npm", "install", "--save-dev", *missing], cwd=run_dir,
                       capture_output=True, text=True, timeout=300)
    if need_ui:
        subprocess.run(["npx", "playwright", "install", "chromium"], cwd=run_dir,
                       capture_output=True, text=True, timeout=600)


def run_playwright(run_dir: Path, test_files: List[str], timeout: int, log, tag: str = "") -> Dict[str, int]:
    out = {"passed": 0, "failed": 0}
    if not test_files:
        return out
    report = run_dir / ".waa" / f"pw_report{tag}.json"
    env = dict(os.environ, PLAYWRIGHT_JSON_OUTPUT_NAME=str(report))
    if not (run_dir / "node_modules" / "@playwright" / "test").exists():
        log("playwright not installed in run dir; skipping UI tests"); out["failed"] = -1; return out
    cmd = ["npx", "--no-install", "playwright", "test", *test_files, "--reporter=json"]
    try:
        subprocess.run(cmd, cwd=run_dir, capture_output=True, text=True, timeout=timeout, env=env)
        data = json.loads(report.read_text()) if report.exists() else {}
        stats = data.get("stats", {})
        out["passed"] = int(stats.get("expected", 0))
        out["failed"] = int(stats.get("unexpected", 0)) + int(stats.get("flaky", 0))
    except Exception as e:
        log(f"playwright failed: {e}")
        out["failed"] = -1
    return out


def run_jest(run_dir: Path, test_files: List[str], timeout: int, log, tag: str = "") -> Dict[str, int]:
    out = {"passed": 0, "failed": 0}
    if not test_files:
        return out
    report = run_dir / ".waa" / f"jest_report{tag}.json"
    if not (run_dir / "node_modules" / "jest").exists():
        log("jest not installed in run dir; skipping API tests"); out["failed"] = -1; return out
    cmd = ["npx", "--no-install", "jest", *test_files, "--json", f"--outputFile={report}", "--forceExit"]
    try:
        subprocess.run(cmd, cwd=run_dir, capture_output=True, text=True, timeout=timeout)
        data = json.loads(report.read_text()) if report.exists() else {}
        out["passed"] = int(data.get("numPassedTests", 0))
        out["failed"] = int(data.get("numFailedTests", 0))
    except Exception as e:
        log(f"jest failed: {e}")
        out["failed"] = -1
    return out


def start_server(run_dir: Path, log) -> Optional[subprocess.Popen]:
    if not (run_dir / "index.js").exists():
        log("no index.js; cannot start server")
        return None
    kill_servers()
    proc = subprocess.Popen(["node", "index.js"], cwd=run_dir,
                            stdout=open(run_dir / ".waa" / "eval_server.log", "a"),
                            stderr=subprocess.STDOUT, preexec_fn=os.setsid)
    for _ in range(40):
        if port_open(3000):
            return proc
        if proc.poll() is not None:
            log("server exited early")
            return None
        time.sleep(0.5)
    log("server did not open port 3000")
    return proc


def stop_server(proc: Optional[subprocess.Popen]):
    if proc and proc.poll() is None:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except Exception:
            pass
    kill_servers()


def is_visual_oracle(rel: Path) -> bool:
    """tests/hidden/visual/ui.test.js: the oracle of a visual-bug task."""
    parts = Path(rel).parts
    return "hidden" in parts and "visual" in parts


def evaluate(run_dir: Path, hidden_src: Optional[Path], timeout: int, log) -> Dict[str, int]:
    """Run visible tests (under tests/) and hidden tests (copied to tests/hidden/).
    Hidden tests under tests/hidden/visual/ are the visual oracles; they are counted on their own."""
    res = {"visible_passed": 0, "visible_failed": 0, "hidden_passed": 0, "hidden_failed": 0,
           "visual_passed": 0, "visual_failed": 0}
    tests_dir = run_dir / "tests"
    if hidden_src and hidden_src.exists():
        dst = tests_dir / "hidden"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(hidden_src, dst)

    def collect(base: Path, exclude_hidden: bool):
        ui, api = [], []
        if not base.exists():
            return ui, api
        for p in base.rglob("*.test.js"):
            rel = p.relative_to(run_dir)
            if exclude_hidden and "hidden" in rel.parts:
                continue
            (ui if p.name == "ui.test.js" else api).append(str(rel))
        return ui, api

    vis_ui, vis_api = collect(tests_dir, exclude_hidden=True)
    hid_ui, hid_api = collect(tests_dir / "hidden", exclude_hidden=False) if hidden_src else ([], [])
    oracle_ui = [f for f in hid_ui if is_visual_oracle(Path(f))]
    hid_ui = [f for f in hid_ui if f not in oracle_ui]

    ensure_test_deps(run_dir, bool(vis_ui or hid_ui or oracle_ui), bool(vis_api or hid_api), log)

    server = start_server(run_dir, log) if (vis_ui or hid_ui) else None
    try:
        v_ui = run_playwright(run_dir, vis_ui, timeout, log, "_visible")
        h_ui = run_playwright(run_dir, hid_ui, timeout, log, "_hidden")
    finally:
        stop_server(server)
    if oracle_ui:
        server = start_server(run_dir, log)      # fresh app state for the oracle
        try:
            o_ui = run_playwright(run_dir, oracle_ui, timeout, log, "_visual")
        finally:
            stop_server(server)
        res["visual_passed"], res["visual_failed"] = o_ui["passed"], o_ui["failed"]
    v_api = run_jest(run_dir, vis_api, timeout, log, "_visible")
    h_api = run_jest(run_dir, hid_api, timeout, log, "_hidden")

    res["visible_passed"] = v_ui["passed"] + v_api["passed"]
    res["visible_failed"] = v_ui["failed"] + v_api["failed"]
    res["hidden_passed"] = h_ui["passed"] + h_api["passed"]
    res["hidden_failed"] = h_ui["failed"] + h_api["failed"]
    return res


# ------------------------------------------------------------- metrics reading

def list_price(usage: Dict[str, Any]) -> float:
    """Cost of a usage record without the prompt-cache discount (equal to cost_usd when no cache was used)."""
    return usage.get("uncached_cost_usd", usage.get("cost_usd", 0.0)) or 0.0


def collect_metrics(run_dir: Path) -> Dict[str, Any]:
    m: Dict[str, Any] = {"models": "", "llm_calls": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                         "cost_usd": 0.0, "cache_read_tokens": 0, "billed_cost_usd": 0.0,
                         "tool_calls": 0, "tool_errors": 0, "plan_tasks": 0,
                         "review_rejects": 0, "review_rounds": 0, "turns": 0, "hit_turn_limit": "",
                         "gate_fired": "", "vision_rounds": "", "vision_issues": "", "vision_verdict": "",
                         "vision_cost_usd": "",
                         # in results.jsonl only: results.csv keeps its original columns
                         "lessons_used": 0, "lessons_stored": 0}
    usage_path = run_dir / ".waa" / "usage.json"
    if usage_path.exists():
        try:
            entries = json.loads(usage_path.read_text())
            m["models"] = "+".join(sorted({str(u.get("model", "")).replace("us.anthropic.claude-", "") for u in entries if u.get("model")}))
            for u in entries:
                for k in ("input_tokens", "output_tokens", "total_tokens", "cache_read_tokens"):
                    m[k] += u.get(k, 0)
                m["cost_usd"] += list_price(u)
                m["billed_cost_usd"] += u.get("cost_usd", 0)
                m["llm_calls"] += u.get("calls", 0)
                m["turns"] += u.get("turns", 0)
                if u.get("role") == "agent":         # the plain single agent; a team has no single limit
                    m["hit_turn_limit"] = int(not u.get("terminated"))
        except Exception:
            pass
    m["cost_usd"] = round(m["cost_usd"], 6)
    m["billed_cost_usd"] = round(m["billed_cost_usd"], 6)
    m.update(vision_metrics(run_dir))

    for ev in EventLog.read(run_dir):
        t = ev["type"]
        if t == "tool_call":
            m["tool_calls"] += 1
        elif t == "tool_result" and not ev["data"].get("ok"):
            m["tool_errors"] += 1
        elif t == "plan_created":
            m["plan_tasks"] = len(ev["data"].get("tasks", []))
        elif t == "memory_retrieved":
            m["lessons_used"] += len(ev["data"].get("lessons", []))
        elif t == "memory_stored":
            m["lessons_stored"] += len(ev["data"].get("lessons", []))
        elif t == "review_verdict":
            m["review_rounds"] += 1
            if ev["data"].get("verdict") == "REJECT":
                m["review_rejects"] += 1
    return m


def bug_task_app(target: str) -> Optional[str]:
    """The app a functional planted-bug task (targets/bugfix_<id>) was made from, from the generator's list."""
    if not target.startswith("bugfix_"):
        return None
    try:
        sys.path.insert(0, str(ROOT / "experiments" / "tools"))
        from make_bugfix_targets import BUGS
    except Exception:
        return None
    return next((b["app"] for b in BUGS if f"bugfix_{b['id']}" == target), None)


def set_vision_app(cfg: Dict[str, Any], target: str):
    """With the vision gate on, a build task is reviewed on its own views (experiments/vision_views.json
    has an entry named like the target) and a functional planted-bug task on the views of the app it
    was made from. Tasks that already name their app or list views keep them."""
    vision = cfg.get("vision") or {}
    if not vision.get("enabled") or vision.get("app") or vision.get("views"):
        return
    try:
        known = json.loads((ROOT / "experiments" / "vision_views.json").read_text())
    except Exception:
        return
    app = target if target in known else bug_task_app(target)
    if app in known:
        vision["app"] = app


def vision_metrics(run_dir: Path) -> Dict[str, Any]:
    """Columns of the vision gate, from .waa/vision.json. Empty when vision is off for this run;
    gate_fired 0 when it was on but the agent never said <terminate> (the turn limit ended the run)."""
    try:
        cfg = json.loads((run_dir / ".waa" / "config.json").read_text())
    except Exception:
        return {}
    if not (cfg.get("vision") or {}).get("enabled") or (cfg.get("team") or {}).get("enabled"):
        return {}
    out = {"gate_fired": 0, "vision_rounds": 0, "vision_issues": 0, "vision_verdict": "", "vision_cost_usd": 0.0}
    path = run_dir / ".waa" / "vision.json"
    if path.exists():
        try:
            v = json.loads(path.read_text())
            out.update(gate_fired=int(bool(v.get("gate_fired"))), vision_rounds=v.get("rounds", 0),
                       vision_issues=v.get("issues_first", 0),
                       vision_verdict=v.get("final_verdict") or ("error" if v.get("errors") else ""),
                       vision_cost_usd=round(list_price(v.get("usage") or {}), 6))
        except Exception:
            pass
    return out


# ------------------------------------------------------------------- one run

def run_one(target: str, setting: str, repeat: int, args, log) -> Dict[str, Any]:
    run_name = f"{target}__{setting}__r{repeat}"
    src = ROOT / "targets" / target
    run_dir = Path(args.runs_dir) / run_name
    hidden = Path(args.hidden_dir) / target

    row: Dict[str, Any] = {k: "" for k in CSV_FIELDS}
    row.update(run_name=run_name, target=target, setting=setting, repeat=repeat,
               started=datetime.now().isoformat(timespec="seconds"), status="running", notes="")

    log(f"=== {run_name} ===")
    copy_target(src, run_dir)

    cfg_path = run_dir / ".waa" / "config.json"
    cfg = json.loads(cfg_path.read_text())
    for k, v in SETTINGS[setting].items():
        set_nested(cfg, k, v)
    if cfg["memory"]["enabled"]:
        cfg["memory"].update(store=str(Path(args.memory_store).resolve()), learn=args.memory_learn)
    if args.dry_run:
        cfg["llm_type"] = "mock"
        cfg["max_turns"] = 3
        cfg.setdefault("team", {}).update({"coder_max_turns": 3, "reviewer_max_turns": 3})
    if args.model:
        cfg["model"] = args.model
    set_backend(cfg, args.backend, args.dry_run)
    set_vision_app(cfg, target)
    cfg_path.write_text(json.dumps(cfg, indent=2))

    kill_servers()
    t0 = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "waa.cli", "--working-dir", str(run_dir)],
            cwd=ROOT, capture_output=True, text=True, timeout=args.agent_timeout)
        row["agent_exit_code"] = proc.returncode
        (run_dir / ".waa" / "runner_stdout.log").write_text(proc.stdout + "\n--- stderr ---\n" + proc.stderr)
        if proc.returncode != 0:
            row["notes"] += f"agent exit {proc.returncode}; "
    except subprocess.TimeoutExpired:
        row["agent_exit_code"] = -1
        row["notes"] += "agent timeout; "
    row["wall_sec"] = round(time.time() - t0, 1)
    kill_servers()

    row.update(collect_metrics(run_dir))

    agent_failed = row["agent_exit_code"] not in (0, "") or row["llm_calls"] == 0
    if agent_failed:
        row["status"] = "failed"
        row["notes"] += "agent produced no run (see .waa/runner_stdout.log); evaluation skipped; "
        log(f"  -> FAILED: {row['notes']}")
        return row
    if not (run_dir / "index.js").exists():
        row["notes"] += "no index.js produced; "

    if not args.dry_run and not args.no_tests:
        try:
            row.update(evaluate(run_dir, hidden if hidden.exists() else None, args.test_timeout, log))
        except Exception as e:
            row["notes"] += f"eval error: {e}; "
    row["status"] = "done"
    if row["gate_fired"] != "" or row["visual_passed"] or row["visual_failed"]:
        log(f"  -> vision: gate_fired={row['gate_fired']} rounds={row['vision_rounds']} issues={row['vision_issues']} "
            f"verdict={row['vision_verdict'] or '-'} cost~${row['vision_cost_usd'] or 0} "
            f"visual oracle {row['visual_passed']}/{row['visual_failed']}")
    log(f"  -> visible {row['visible_passed']}/{row['visible_failed']} hidden {row['hidden_passed']}/{row['hidden_failed']} "
        f"tokens={row['total_tokens']} cost~${row['cost_usd']} rejects={row['review_rejects']} {row['wall_sec']}s")
    return row


# ---------------------------------------------------------------------- main

def hit_daily_quota(run_dir: Path) -> bool:
    """True when the agent of a failed run stopped on Bedrock's daily token limit."""
    log_path = run_dir / ".waa" / "runner_stdout.log"
    try:
        return "tokens per day" in log_path.read_text(errors="replace")
    except OSError:
        return False


def existing_runs(csv_path: Path) -> set:
    if not csv_path.exists():
        return set()
    with open(csv_path, newline="") as f:
        # rows from runs where the agent never ran (no LLM calls) do not count as done
        return {r["run_name"] for r in csv.DictReader(f)
                if r.get("status") == "done" and str(r.get("llm_calls", "0")) not in ("", "0")}


def append_row(results_dir: Path, row: Dict[str, Any]):
    results_dir.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "results.csv"
    jsonl = results_dir / "results.jsonl"
    # If the column set changed since the file was created, rebuild it from results.jsonl.
    if csv_path.exists():
        with open(csv_path, newline="") as f:
            header = next(csv.reader(f), [])
        if header != list(CSV_FIELDS) and jsonl.exists():
            old = [json.loads(l) for l in jsonl.read_text().splitlines() if l.strip()]
            with open(csv_path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                w.writeheader()
                for r in old:
                    w.writerow({k: r.get(k, "") for k in CSV_FIELDS})
    new = not csv_path.exists()
    with open(csv_path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in CSV_FIELDS})
    with open(results_dir / "results.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--targets", nargs="+", required=True, help="folder names under targets/")
    ap.add_argument("--settings", nargs="+", default=["baseline", "team"], choices=list(SETTINGS))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--runs-dir", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--results-dir", default=str(ROOT / "experiments" / "results"))
    ap.add_argument("--hidden-dir", default=str(ROOT / "experiments" / "hidden_tests"))
    ap.add_argument("--agent-timeout", type=int, default=3600, help="seconds per agent run")
    ap.add_argument("--test-timeout", type=int, default=300)
    ap.add_argument("--model", default=None, help="override model id")
    ap.add_argument("--backend", default="bedrock", choices=list(BACKEND_KEYS),
                    help="where the model calls go: bedrock (AWS_BEARER_TOKEN_BEDROCK) or the Claude API "
                         "(WAA_ANTHROPIC_API_KEY); the model is the same, so runs on either can be compared")
    ap.add_argument("--prompt-cache", action="store_true",
                    help="Bedrock prompt caching for every model call of the runs: same prompts and answers, "
                         "but cache reads are not counted against the daily token limit and cost a tenth")
    ap.add_argument("--dry-run", action="store_true", help="mock LLM, no tests; checks the pipeline")
    ap.add_argument("--no-tests", action="store_true", help="skip test evaluation")
    ap.add_argument("--force", action="store_true", help="redo runs already in results.csv")
    ap.add_argument("--memory-store", default=str(ROOT / "experiments" / "memory" / "frozen.json"),
                    help="lessons for settings with memory on; read-only, so repeats stay independent")
    args = ap.parse_args(argv)
    args.memory_learn = False  # run_memory_curve.py is the experiment where the store grows

    if any(SETTINGS[s]["memory.enabled"] for s in args.settings) and not Path(args.memory_store).exists():
        ap.error(f"memory store {args.memory_store} not found; without lessons the run would just be a baseline. "
                 "See 'Long-term memory' in experiments/README.md")

    results_dir = Path(args.results_dir)
    done = set() if args.force else existing_runs(results_dir / "results.csv")
    log_path = results_dir / "runner.log"
    results_dir.mkdir(parents=True, exist_ok=True)

    def log(msg: str):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(log_path, "a") as f:
            f.write(line + "\n")

    if args.prompt_cache:
        os.environ["WAA_BEDROCK_CACHE"] = "1"      # read by BedrockLanguageModel in the agent processes
    key_env = BACKEND_KEYS[args.backend]
    if not args.dry_run and not os.getenv(key_env):
        print(f"ERROR: {key_env} is not set. Run:  export {key_env}=...  (or use --dry-run)")
        sys.exit(2)

    plan = [(t, s, r) for t in args.targets for s in args.settings for r in range(1, args.repeats + 1)]
    log(f"{len(plan)} runs planned, {sum(f'{t}__{s}__r{r}' in done for t, s, r in plan)} already done")
    for target, setting, repeat in plan:
        name = f"{target}__{setting}__r{repeat}"
        if name in done:
            continue
        if not (ROOT / "targets" / target).exists():
            log(f"skip {name}: targets/{target} not found")
            continue
        row = run_one(target, setting, repeat, args, log)
        append_row(results_dir, row)
        if row["status"] == "failed" and hit_daily_quota(Path(args.runs_dir) / name):
            # Every later run would fail at its first call; stop, so they can be run once the quota is back.
            log("stopped: the daily token quota is used up; run the same command again later")
            sys.exit(3)
    log("all done")


if __name__ == "__main__":
    main()
