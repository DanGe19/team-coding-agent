#!/usr/bin/env python3
"""
Results table of the vision experiment: the single agent without and with the vision gate.

    python experiments/tools/vision_table.py                      # markdown to stdout
    python experiments/tools/vision_table.py --out table.md       # ... and to a file
    python experiments/tools/vision_table.py --results other.csv --runs-dir experiments/runs

Input is the results.csv the experiment runner writes. Tasks whose name starts with "vbug_" are
visual-bug tasks: their planted bug counts as fixed when every check of the hidden visual oracle
passes. Tasks whose name starts with "bugfix_" are functional-bug tasks: fixed when every hidden
functional test passes. All other tasks are build-from-scratch tasks, compared on the hidden
functional tests, or on the visible tests when a task has no hidden ones (marked).
A run whose folder has no index.js is marked: the agent produced no app at all.
"""
import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RESULTS = ROOT / "experiments" / "runs" / "vision_results" / "results.csv"
DEFAULT_RUNS = ROOT / "experiments" / "runs"
BASE, VISION = "baseline_haiku", "vision_haiku"
NO_APP = "†"
VISIBLE = "‡"


def num(row: Dict[str, str], key: str) -> float:
    try:
        return float(row.get(key) or 0)
    except ValueError:
        return 0.0


def mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def millions(x: float) -> str:
    return f"{x / 1e6:.2f}M"


def load(path: Path) -> List[Dict[str, str]]:
    """Finished runs only; when a run was repeated, its last finished row counts."""
    with open(path, newline="") as f:
        rows = [r for r in csv.DictReader(f)
                if r.get("status") == "done" and str(r.get("llm_calls", "0")) not in ("", "0")]
    return list({r["run_name"]: r for r in rows}.values())


def is_bug_task(target: str) -> bool:
    return target.startswith("vbug_")


def is_functional_bug_task(target: str) -> bool:
    return target.startswith("bugfix_")


def fixed(row: Dict[str, str]) -> bool:
    return num(row, "visual_passed") > 0 and num(row, "visual_failed") == 0


def functional_fixed(row: Dict[str, str]) -> bool:
    return num(row, "hidden_passed") > 0 and num(row, "hidden_failed") == 0


def cached(row: Dict[str, str]) -> bool:
    return num(row, "cache_read_tokens") > 0


def hidden(row: Dict[str, str]) -> str:
    return f"{int(num(row, 'hidden_passed'))}/{int(num(row, 'hidden_failed'))}"


def visible(row: Dict[str, str]) -> str:
    return f"{int(num(row, 'visible_passed'))}/{int(num(row, 'visible_failed'))}"


class Table:
    def __init__(self, rows: List[Dict[str, str]], runs_dir: Path, base: str = BASE, vision: str = VISION):
        self.rows = [r for r in rows if r["setting"] in (base, vision)]
        self.runs_dir, self.base, self.vision = runs_dir, base, vision
        self.targets = list(dict.fromkeys(r["target"] for r in self.rows))      # in the order they ran
        self.any_no_app = False
        self.any_visible = False

    def runs(self, target: str, setting: str) -> List[Dict[str, str]]:
        return sorted((r for r in self.rows if r["target"] == target and r["setting"] == setting),
                      key=lambda r: int(num(r, "repeat")))

    def no_app(self, row: Dict[str, str]) -> bool:
        folder = self.runs_dir / row["run_name"]
        return folder.is_dir() and not (folder / "index.js").exists()

    def per_repeat(self, rows: List[Dict[str, str]], cell) -> str:
        return ", ".join(cell(r) for r in rows) or "-"

    def no_hidden_tests(self, target: str) -> bool:
        return not any(num(r, "hidden_passed") + num(r, "hidden_failed") for r in self.rows if r["target"] == target)

    def tests_cell(self, row: Dict[str, str]) -> str:
        """Hidden tests of a build run; the visible ones (marked) when its task has no hidden tests."""
        if self.no_hidden_tests(row["target"]):
            self.any_visible = True
            cell = visible(row) + VISIBLE
        else:
            cell = hidden(row)
        if self.no_app(row):
            self.any_no_app = True
            cell += NO_APP
        return cell

    # ------------------------------------------------------------ sections

    def bugs(self) -> List[str]:
        tasks = [t for t in self.targets if is_bug_task(t)]
        if not tasks:
            return []
        out = self.bug_table(tasks, fixed, "## Visual-bug tasks: was the planted bug fixed?",
                             "A bug counts as fixed when every check of the task's hidden visual oracle passes. "
                             "Sent back and last verdict are listed per repeat.")
        out += ["", "Hidden functional tests of the same runs (passed/failed per repeat; 0/0 = the task has none):", "",
                "| Task | Baseline | Vision |", "|---|---|---|"]
        for t in tasks:
            out.append(f"| {t} | {self.per_repeat(self.runs(t, self.base), hidden)} | "
                       f"{self.per_repeat(self.runs(t, self.vision), hidden)} |")
        return out + [""]

    def functional_bugs(self) -> List[str]:
        tasks = [t for t in self.targets if is_functional_bug_task(t)]
        if not tasks:
            return []
        out = self.bug_table(tasks, functional_fixed, "## Functional-bug tasks: was the planted bug fixed?",
                             "These bugs are not visual. A bug counts as fixed when every hidden functional test "
                             "passes. Sent back and last verdict are listed per repeat.")
        out += ["", "Hidden functional tests (passed/failed per repeat):", "",
                "| Task | Baseline | Vision |", "|---|---|---|"]
        for t in tasks:
            out.append(f"| {t} | {self.per_repeat(self.runs(t, self.base), hidden)} | "
                       f"{self.per_repeat(self.runs(t, self.vision), hidden)} |")
        return out + [""]

    def bug_table(self, tasks: List[str], fixed, heading: str, note: str) -> List[str]:
        out = [heading, "", note, "",
               "| Task | Baseline fixed | Vision fixed | Baseline tokens (mean) | Vision tokens (mean) | "
               "Baseline cost (mean) | Vision cost (mean) | Vision: sent back | Vision: last verdict |",
               "|---|---|---|---|---|---|---|---|---|"]
        all_b, all_v = [], []
        for t in tasks:
            b, v = self.runs(t, self.base), self.runs(t, self.vision)
            all_b += b
            all_v += v
            out.append(
                f"| {t} | {sum(map(fixed, b))} of {len(b)} | {sum(map(fixed, v))} of {len(v)} | "
                f"{millions(mean([num(r, 'total_tokens') for r in b]))} | "
                f"{millions(mean([num(r, 'total_tokens') for r in v]))} | "
                f"${mean([num(r, 'cost_usd') for r in b]):.2f} | ${mean([num(r, 'cost_usd') for r in v]):.2f} | "
                f"{self.per_repeat(v, lambda r: r.get('vision_rounds') or '-')} | "
                f"{self.per_repeat(v, lambda r: r.get('vision_verdict') or '-')} |")
        out.append(
            f"| **All {len(tasks)}** | **{sum(map(fixed, all_b))} of {len(all_b)}** | "
            f"**{sum(map(fixed, all_v))} of {len(all_v)}** | "
            f"{millions(mean([num(r, 'total_tokens') for r in all_b]))} | "
            f"{millions(mean([num(r, 'total_tokens') for r in all_v]))} | "
            f"${mean([num(r, 'cost_usd') for r in all_b]):.2f} | ${mean([num(r, 'cost_usd') for r in all_v]):.2f} | | |")
        return out

    def builds(self) -> List[str]:
        tasks = [t for t in self.targets if not is_bug_task(t) and not is_functional_bug_task(t)]
        if not tasks:
            return []
        out = ["## Build-from-scratch tasks", "",
               "| Task | Arm | Hidden tests passed/failed | Tokens | Cost (mean) | Turns | Sent back | Last verdict |",
               "|---|---|---|---|---|---|---|---|"]
        limit = False
        for t in tasks:
            for setting, arm in ((self.base, "baseline"), (self.vision, "vision")):
                rr = self.runs(t, setting)
                limit = limit or any(r.get("hit_turn_limit") == "1" for r in rr)
                gate = arm == "vision"
                turns = self.per_repeat(rr, lambda r: f"{int(num(r, 'turns'))}" + ("*" if r.get("hit_turn_limit") == "1" else ""))
                out.append(
                    f"| {t} | {arm} | {self.per_repeat(rr, self.tests_cell)} | "
                    f"{self.per_repeat(rr, lambda r: millions(num(r, 'total_tokens')))} | "
                    f"${mean([num(r, 'cost_usd') for r in rr]):.2f} | {turns} | "
                    f"{self.per_repeat(rr, lambda r: r.get('vision_rounds') or '-') if gate else '-'} | "
                    f"{self.per_repeat(rr, lambda r: r.get('vision_verdict') or '-') if gate else '-'} |")
        out.append("")
        if limit:
            out += ["`*` the run ended at the turn limit: the agent never said it was finished, so the vision gate "
                    "never ran.", ""]
        if self.any_no_app:
            out += [f"`{NO_APP}` the agent produced no app (no index.js in the run folder), so every test failed "
                    "or could not start.", ""]
        if self.any_visible:
            out += [f"`{VISIBLE}` the task has no hidden tests: these are its visible tests, which the agent could "
                    "run itself.", ""]
        return out

    def gate(self) -> List[str]:
        v = [r for r in self.rows if r["setting"] == self.vision]
        if not v:
            return []
        fired = [r for r in v if r.get("gate_fired") == "1"]
        sent = [r for r in fired if num(r, "vision_rounds") >= 1]
        verdicts = {k: sum(r.get("vision_verdict") == k for r in fired) for k in ("pass", "fail", "error")}
        return ["## What the gate did", "",
                f"- Vision runs: {len(v)}. The gate reviewed {len(fired)} of them; in the other {len(v) - len(fired)} "
                f"the agent never said it was finished.",
                f"- It sent the agent back at least once in {len(sent)} runs "
                f"({sum(int(num(r, 'vision_rounds')) for r in sent)} send-backs in all).",
                f"- Last verdict: pass in {verdicts['pass']} runs, fail in {verdicts['fail']} "
                f"(the agent may finish after two send-backs), review error in {verdicts['error']}.", ""]

    def cost(self) -> List[str]:
        rows = self.rows
        b = [r for r in rows if r["setting"] == self.base]
        v = [r for r in rows if r["setting"] == self.vision]
        with_cache = [r for r in rows if cached(r)]
        billed = sum(num(r, "billed_cost_usd") if cached(r) else num(r, "cost_usd") for r in rows)
        out = ["## Cost", "",
               "Cost is the list price of the tokens without the prompt cache for every run, so the arms and "
               "the runs made before and after the cache was switched on compare.", "",
               f"- {len(rows)} runs, {millions(sum(num(r, 'total_tokens') for r in rows))} tokens, "
               f"${sum(num(r, 'cost_usd') for r in rows):.2f} at list price "
               f"(baseline ${sum(num(r, 'cost_usd') for r in b):.2f}, vision ${sum(num(r, 'cost_usd') for r in v):.2f}).",
               f"- The critic's own share of the vision runs: ${sum(num(r, 'vision_cost_usd') for r in v):.2f}. "
               f"The rest of the difference is the agent's extra turns after it is sent back."]
        if with_cache:
            out.append(f"- {len(with_cache)} runs used the prompt cache (same prompts, same model): "
                       f"${sum(num(r, 'cost_usd') for r in with_cache):.2f} at list price, "
                       f"${sum(num(r, 'billed_cost_usd') for r in with_cache):.2f} billed. "
                       f"Billed for all {len(rows)} runs: ${billed:.2f}.")
        return out + [""]

    def markdown(self, title: str, source: str) -> str:
        n_tasks = len(self.targets)
        model = "+".join(sorted({r.get("models", "") for r in self.rows if r.get("models")})) or "?"
        head = [f"# {title}", "",
                f"{len(self.rows)} runs on {n_tasks} tasks, model {model}: the single agent without the vision gate "
                f"(baseline) and with it (vision).", ""]
        return "\n".join(head + self.bugs() + self.functional_bugs() + self.builds() + self.gate() + self.cost()
                         + [f"Source: `{source}`."]) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--results", default=str(DEFAULT_RESULTS), help="results.csv of the experiment runner")
    ap.add_argument("--runs-dir", default=str(DEFAULT_RUNS), help="where the run folders are")
    ap.add_argument("--out", default=None, help="also write the markdown to this file")
    ap.add_argument("--title", default="Vision loop: baseline against vision")
    args = ap.parse_args(argv)
    results = Path(args.results)
    try:
        source = str(results.resolve().relative_to(ROOT))
    except ValueError:
        source = str(results)
    text = Table(load(results), Path(args.runs_dir)).markdown(args.title, source)
    if args.out:
        Path(args.out).write_text(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
