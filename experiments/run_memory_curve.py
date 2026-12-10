#!/usr/bin/env python3
"""
Learning curve for long-term memory.

    python experiments/run_memory_curve.py --sequence kanban pixel_board park_waits room_booking --repeats 2

Each repeat runs the tasks in the given order, once per setting:
  baseline  memory off
  memory    memory on; starts with an EMPTY store that grows from task to task

One row per run → results/memory_curve.csv. The store of repeat k is
results/memory_stores/r<k>.json, with a copy after every step (r<k>_after<step>.json).
Re-running resumes: a step always starts from the copy saved after the previous step, so an
interrupted run cannot leave its lessons behind. A failed step ends that repeat, because the
later steps depend on it.
"""
import argparse
import csv
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import run_experiments as rx

FIELDS = ["step"] + rx.CSV_FIELDS + ["lessons_used", "lessons_stored"]


def append_row(path: Path, row):
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def restore_store(store: Path, snapshot: Path):
    """Put the store back to how it was after the previous step (no snapshot = empty)."""
    store.unlink(missing_ok=True)
    if snapshot.exists():
        shutil.copy(snapshot, store)


def check_order(csv_path: Path, sequence):
    """Finished rows must sit at the same step, or the saved stores would not match this sequence."""
    if not csv_path.exists():
        return
    with open(csv_path, newline="") as f:
        for r in csv.DictReader(f):
            step = int(r["step"])
            if step > len(sequence) or sequence[step - 1] != r["target"]:
                sys.exit(f"{csv_path} was made with another task order ({r['target']} was step {step}). "
                         "Use the same --sequence (tasks may be added at the end) or another --results-dir.")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sequence", nargs="+", required=True, help="folder names under targets/, in order")
    ap.add_argument("--settings", nargs="+", default=["baseline", "memory"], choices=["baseline", "memory"])
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--runs-dir", default=None, help="default: experiments/runs/memory_curve")
    ap.add_argument("--results-dir", default=None, help="default: experiments/results")
    ap.add_argument("--hidden-dir", default=str(rx.ROOT / "experiments" / "hidden_tests"))
    ap.add_argument("--agent-timeout", type=int, default=3600, help="seconds per agent run")
    ap.add_argument("--test-timeout", type=int, default=300)
    ap.add_argument("--model", default=None, help="override model id")
    ap.add_argument("--backend", default="bedrock", choices=list(rx.BACKEND_KEYS),
                    help="bedrock (AWS_BEARER_TOKEN_BEDROCK) or the Claude API (WAA_ANTHROPIC_API_KEY); same model")
    ap.add_argument("--dry-run", action="store_true", help="mock LLM, no tests; checks the pipeline")
    ap.add_argument("--no-tests", action="store_true", help="skip test evaluation")
    args = ap.parse_args(argv)
    args.memory_learn = True
    # Mock rows must never count as finished real runs, so a dry run gets its own (git-ignored) folder.
    runs = rx.ROOT / "experiments" / "runs" / ("memory_curve_dry" if args.dry_run else "memory_curve")
    args.runs_dir = args.runs_dir or str(runs)
    args.results_dir = args.results_dir or str(
        runs / "results" if args.dry_run else rx.ROOT / "experiments" / "results")

    if len(set(args.sequence)) != len(args.sequence):
        ap.error("a task may appear only once in --sequence")
    missing = [t for t in args.sequence if not (rx.ROOT / "targets" / t).exists()]
    if missing:
        ap.error(f"not found under targets/: {', '.join(missing)}")
    return args


def main(argv=None):
    args = parse_args(argv)
    key_env = rx.BACKEND_KEYS[args.backend]
    if not args.dry_run and not os.getenv(key_env):
        sys.exit(f"ERROR: {key_env} is not set (or use --dry-run)")
    results_dir = Path(args.results_dir)
    stores = results_dir / "memory_stores"
    stores.mkdir(parents=True, exist_ok=True)
    csv_path = results_dir / "memory_curve.csv"
    check_order(csv_path, args.sequence)
    done = rx.existing_runs(csv_path)

    def log(msg: str):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(results_dir / "runner.log", "a") as f:
            f.write(line + "\n")

    names = [f"{t}__{s}__r{r}" for r in range(1, args.repeats + 1) for s in args.settings for t in args.sequence]
    log(f"memory curve: {len(names)} runs planned, {sum(n in done for n in names)} already done")

    failed = False
    for repeat in range(1, args.repeats + 1):
        for setting in args.settings:
            store = stores / f"r{repeat}.json"
            args.memory_store = str(store)
            for step, target in enumerate(args.sequence, start=1):
                if f"{target}__{setting}__r{repeat}" in done:
                    continue
                after = stores / f"r{repeat}_after{step}.json"
                if setting == "memory":
                    after.unlink(missing_ok=True)
                    restore_store(store, stores / f"r{repeat}_after{step - 1}.json")
                row = rx.run_one(target, setting, repeat, args, log)
                if setting == "memory" and row["status"] == "done" and store.exists():
                    shutil.copy(store, after)
                append_row(csv_path, {**row, "step": step})
                if row["status"] != "done":
                    log(f"stopping repeat {repeat} ({setting}) at step {step}; re-run to resume")
                    failed = True
                    break
    log("all done" if not failed else "finished with failed runs")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
