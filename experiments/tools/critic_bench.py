#!/usr/bin/env python3
"""
Critic benchmark for the vision loop: does the model notice a defect in a screenshot,
and does the image add anything over the measurements? No agent runs are involved.

A *page* is one view of one app, either clean (a reference app as it is) or with one planted
defect (a patch from experiments/critic_bench_defects.json applied to a copy). Ground truth is
whether the patch was applied. Every page is captured once (screenshots + layout probe), then
the critic reviews it under three conditions:

    both    screenshots and probe findings      (what the vision gate uses)
    probe   probe findings only, no screenshots
    image   screenshots only, no probe findings

    python experiments/tools/critic_bench.py build --set dev        # copies + captures, no API calls
    python experiments/tools/critic_bench.py run   --set dev --dry-run
    python experiments/tools/critic_bench.py run   --set dev --repeats 1 --conditions both
    python experiments/tools/critic_bench.py table --set dev
    python experiments/tools/critic_bench.py freeze                 # then, and only then, --set bench

Sets: "dev" pages are for tuning the critic prompt and the probe; "bench" pages are only run
after both are frozen. Everything is written under experiments/runs/critic_bench/ (gitignored).
`run` resumes: a (page, condition, repeat) that already has a row for the current critic version
is skipped.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from waa import vision, vision_critic  # noqa: E402
from waa.llm import API_KEY_ENV  # noqa: E402
from waa.vision_probe import PROBE_JS  # noqa: E402

WORK = ROOT / "experiments" / "runs" / "critic_bench"
VIEWS_FILE = ROOT / "experiments" / "vision_views.json"
DEFECTS_FILE = ROOT / "experiments" / "critic_bench_defects.json"
FROZEN_FILE = ROOT / "experiments" / "critic_frozen.json"       # written by `freeze`; guards the bench set
CONDITIONS = {"both": (True, True), "probe": (False, True), "image": (True, False)}   # (use_images, use_probe)

# Where each app's clean source lives, and which set its clean pages belong to.
# Clean pages of the dev apps are used for tuning; the others are held out.
APPS = {
    "kanban":        {"src": "experiments/reference/kanban", "set": "dev"},
    "nba_standings": {"src": "experiments/reference/nba_standings", "set": "dev",
                      "extra": {"data": "targets/nba_standings/data"}},
    "room_booking":  {"src": "experiments/reference/room_booking", "set": "dev"},
    "park_waits":    {"src": "experiments/reference/park_waits", "set": "bench"},
    "pixel_board":   {"src": "experiments/reference/pixel_board", "set": "bench"},
    "chat_room":     {"src": "experiments/reference/hw3_built/chat_room", "set": "bench"},
    "snake":         {"src": "experiments/reference/hw3_built/snake", "set": "bench"},
    # The HW3 tetris build has a real defect (the board stays blank in test mode, task vbug_10_tetris).
    # Its clean page is the build with one of that task's accepted repairs: the game is created on load
    # in test mode too, so the first frame has something to draw and nothing throws.
    "tetris":        {"src": "experiments/reference/hw3_built/tetris", "set": "bench",
                      "clean_patches": [{"file": "public/game.js",
                                         "find": "  if (!testMode) {\n    reset();\n  }", "with": "  reset();"}]},
}
BUG_INFO = "experiments/hidden_tests/{id}/visual/bug.json"       # written by make_bugfix_targets.py
COPY_IGNORE = shutil.ignore_patterns("node_modules", "tests", ".waa", "test-results", "playwright-report",
                                     "package-lock.json")


def critic_version() -> str:
    """Changes whenever the prompt, the probe or the critic model changes, so results never mix."""
    h = hashlib.sha1((vision_critic.PROMPTS + PROBE_JS + vision_critic.CRITIC_MODEL).encode("utf-8"))
    return h.hexdigest()[:8]


def frozen_version() -> Optional[str]:
    return json.loads(FROZEN_FILE.read_text(encoding="utf-8")).get("version") if FROZEN_FILE.exists() else None


def cmd_freeze(args, log):
    """Record the current critic version as the one the bench set is run with."""
    version = critic_version()
    if FROZEN_FILE.exists() and frozen_version() != version and not args.force:
        sys.exit(f"already frozen at {frozen_version()}; the critic is now {version}. Use --force to replace it.")
    rows = [r for r in read_rows(WORK / "results.jsonl") if r["version"] == version and r["set"] == "dev"]
    data = {"version": version, "model": vision_critic.CRITIC_MODEL, "frozen_on": time.strftime("%Y-%m-%d"),
            "about": "Critic prompts (waa/vision_critic.py PROMPTS), layout probe (waa/vision_probe.py PROBE_JS) "
                     "and critic model, frozen after tuning on the dev set. critic_bench.py refuses to run "
                     "bench pages with any other version.",
            "dev_reviews": len(rows),
            "dev_defect_pages_flagged": f"{sum(1 for r in rows if r['defect'] and r['verdict'] == 'fail')}/"
                                        f"{sum(1 for r in rows if r['defect'])}",
            "dev_clean_pages_flagged": f"{sum(1 for r in rows if not r['defect'] and r['verdict'] == 'fail')}/"
                                       f"{sum(1 for r in rows if not r['defect'])}"}
    FROZEN_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    log(f"frozen at critic version {version}: {FROZEN_FILE}")


def load_defects() -> List[Dict[str, Any]]:
    """Planted patches from the defects file, plus one bench defect per visual-bug task that is built."""
    if not DEFECTS_FILE.exists():
        return []
    data = json.loads(DEFECTS_FILE.read_text(encoding="utf-8"))
    out = list(data["defects"])
    for vid, extra in (data.get("bugs") or {}).items():
        info_path = ROOT / BUG_INFO.format(id=vid)
        if not info_path.exists() or not (ROOT / "targets" / vid / "index.js").exists():
            continue
        info = json.loads(info_path.read_text(encoding="utf-8"))
        app, view = info["view"].split("/")
        out.append({"id": vid, "app": app, "set": "bench", "group": info["group"], "views": [view],
                    "what": info["defect"], "keywords": extra["keywords"], "patches": [], "src": f"targets/{vid}"})
    return out


def variants(which: str) -> List[Dict[str, Any]]:
    """Every app variant of a set: the clean apps plus one variant per defect."""
    views = json.loads(VIEWS_FILE.read_text(encoding="utf-8"))
    out = []
    for app, meta in APPS.items():
        if which in ("all", meta["set"]):
            out.append({"name": f"clean_{app}", "app": app, "set": meta["set"], "defect": None,
                        "views": [v["name"] for v in views[app]["views"]]})
    for d in load_defects():
        if which in ("all", d["set"]):
            out.append({"name": d["id"], "app": d["app"], "set": d["set"], "defect": d,
                        "views": d.get("views") or [v["name"] for v in views[d["app"]]["views"]]})
    return out


def ensure_node_modules(log):
    if (WORK / "node_modules" / "express").exists():
        return
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "package.json").write_text('{"name": "critic-bench", "private": true}\n')
    log("installing express once for all app copies ...")
    subprocess.run(["npm", "install", "--silent", "express@^4.18.2", "express-handlebars@^7.1.2"],
                   cwd=WORK, check=True, capture_output=True, text=True, timeout=600)


def apply_patch(app_dir: Path, patch: Dict[str, Any]):
    path = app_dir / patch["file"]
    text = path.read_text(encoding="utf-8")
    if "append" in patch:
        text = text.rstrip("\n") + "\n" + patch["append"] + "\n"
    else:
        find = patch["find"]
        if text.count(find) != 1:
            raise ValueError(f"{patch['file']}: expected exactly one match of {find!r}, found {text.count(find)}")
        text = text.replace(find, patch["with"])
    path.write_text(text, encoding="utf-8")


def build_variant(v: Dict[str, Any], port: int, log, force: bool = False) -> Dict[str, Any]:
    """Copy the app, plant the defect if there is one, capture its views. Cached on disk."""
    cap_path = WORK / "captures" / f"{v['name']}.json"
    if cap_path.exists() and not force:
        return json.loads(cap_path.read_text())
    meta = APPS[v["app"]]
    app_dir = WORK / "apps" / v["name"]
    if app_dir.exists():
        shutil.rmtree(app_dir)
    src = (v["defect"] or {}).get("src")
    if src:                                    # a visual-bug task: the target folder already has the defect
        shutil.copytree(ROOT / src, app_dir, ignore=COPY_IGNORE)
    else:
        shutil.copytree(ROOT / meta["src"], app_dir, ignore=COPY_IGNORE)
        for dst, extra_src in (meta.get("extra") or {}).items():
            shutil.copytree(ROOT / extra_src, app_dir / dst)
        for patch in meta.get("clean_patches") or []:
            apply_patch(app_dir, patch)
    if v["defect"]:
        for patch in v["defect"]["patches"]:
            apply_patch(app_dir, patch)
    all_views = json.loads(VIEWS_FILE.read_text(encoding="utf-8"))[v["app"]]["views"]
    views = [x for x in all_views if x["name"] in v["views"]]
    shots_dir = WORK / "shots" / v["name"]
    if shots_dir.exists():
        shutil.rmtree(shots_dir)
    cap = vision.capture(app_dir, views, shots_dir, port=port)
    data = cap.to_json()
    data["raw_count"] = len(cap.raw_findings)
    cap_path.parent.mkdir(parents=True, exist_ok=True)
    cap_path.write_text(json.dumps(data, indent=2))
    log(f"built {v['name']}: {len(cap.shots)} shot(s), {len(cap.findings)} finding group(s)"
        + (f", problems: {cap.problems}" if cap.problems else ""))
    return data


def read_rows(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def keyword_hit(defect: Optional[Dict[str, Any]], issues: List[Dict[str, Any]]) -> Optional[bool]:
    """Did a high-severity issue name the planted defect (any keyword, case-insensitive)?"""
    if not defect or not defect.get("keywords"):
        return None
    pattern = re.compile("|".join(defect["keywords"]), re.IGNORECASE)
    return any(i["severity"] == "high" and pattern.search(i["what"] + " " + i["selector"]) for i in issues)


# -------------------------------------------------------------------- commands

def cmd_build(args, log):
    ensure_node_modules(log)
    for v in variants(args.set):
        if args.only and v["name"] not in args.only:
            continue
        data = build_variant(v, args.port, log, force=args.force)
        if args.verbose:
            text = vision.Capture.from_json(data).findings_text()
            print(f"--- {v['name']}\n{text or '(no findings)'}")


def cmd_run(args, log):
    ensure_node_modules(log)
    results_path = WORK / "results.jsonl"
    version = critic_version()
    if args.set != "dev" and version != frozen_version() and not args.dry_run:
        sys.exit(f"bench pages are only run with the frozen critic ({frozen_version() or 'not frozen yet'}); "
                 f"the critic is now {version}. Tune on --set dev, then run `critic_bench.py freeze`.")
    done = {(r["page"], r["condition"], r["repeat"]) for r in read_rows(results_path) if r["version"] == version}
    specs = json.loads(VIEWS_FILE.read_text(encoding="utf-8"))
    todo = []
    for v in variants(args.set):
        if args.only and v["name"] not in args.only:
            continue
        for view in v["views"]:
            for cond in args.conditions:
                for rep in range(1, args.repeats + 1):
                    if (f"{v['name']}/{view}", cond, rep) not in done:
                        todo.append((v, view, cond, rep))
    log(f"critic version {version}: {len(todo)} call(s) to make, {len(done)} already recorded")
    if args.dry_run or not todo:
        return
    if args.limit:
        todo = todo[:args.limit]
    key_env = {"bedrock": "AWS_BEARER_TOKEN_BEDROCK", "anthropic": API_KEY_ENV}[args.backend]
    if not os.getenv(key_env):
        sys.exit(f"{key_env} is not set")
    llm = vision_critic.make_critic_llm({"llm_type": args.backend})
    # Inspection questions depend only on the specification and the view, so clean and planted
    # variants of a page are inspected with the same questions.
    q_path = WORK / f"questions_{version}.json"
    q_cache: Dict[str, Dict[str, List[str]]] = json.loads(q_path.read_text()) if q_path.exists() else {}
    total_in = total_out = 0
    for v, view, cond, rep in todo:
        cap = vision.Capture.from_json(build_variant(v, args.port, log))
        spec = (ROOT / specs[v["app"]]["spec"]).read_text(encoding="utf-8")
        use_images, use_probe = CONDITIONS[cond]
        t0 = time.time()
        try:
            res = vision_critic.critique(cap, spec, llm, use_images=use_images, use_probe=use_probe,
                                         only_views=[view], questions=q_cache.setdefault(v["app"], {}))
            q_path.write_text(json.dumps(q_cache, indent=2))
        except Exception as e:                                   # quota, network: stop, the run can be resumed
            log(f"stopped at {v['name']}/{view} {cond} r{rep}: {e}")
            break
        highs = [i for i in res["issues"] if i["severity"] == "high"]
        row = {"version": version, "model": vision_critic.CRITIC_MODEL, "backend": args.backend, "page": f"{v['name']}/{view}", "variant": v["name"],
               "app": v["app"], "view": view, "set": v["set"], "defect": bool(v["defect"]),
               "group": (v["defect"] or {}).get("group", "clean"), "condition": cond, "repeat": rep,
               "verdict": res["verdict"], "n_high": len(highs), "hit": keyword_hit(v["defect"], res["issues"]),
               "shots": len([s for s in cap.shots if s.view == view]) if use_images else 0,
               "findings": len([f for f in cap.findings if f.get("view") == view]),
               "issues": res["issues"], "checks": res["views"][0].get("checks", []) if res["views"] else [],
               "notes": res["views"][0].get("notes", "") if res["views"] else "",
               "usage": res["usage"], "sec": round(time.time() - t0, 1)}
        with open(results_path, "a") as f:
            f.write(json.dumps(row) + "\n")
        total_in += res["usage"].get("input_tokens", 0)
        total_out += res["usage"].get("output_tokens", 0)
        log(f"{row['page']:<44} {cond:<5} r{rep} -> {res['verdict']:<5} high={len(highs)} hit={row['hit']} "
            f"in={res['usage'].get('input_tokens')} ${res['usage'].get('cost_usd')}")
    log(f"this run: {total_in} input + {total_out} output tokens, about ${llm.usage.cost():.3f}")


def rate(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "-"


def cmd_table(args, log):
    version = args.version or critic_version()
    rows = [r for r in read_rows(WORK / "results.jsonl")
            if r["version"] == version and args.set in ("all", r["set"])]
    if not rows:
        print(f"no rows for critic version {version} in set {args.set}")
        return
    groups = sorted({r["group"] for r in rows if r["defect"]})
    lines = [f"Critic benchmark, set `{args.set}`, critic version `{version}`, model `{rows[0]['model']}`", "",
             "| condition | defect pages flagged | defect named | "
             + " | ".join(f"flagged: {g}" for g in groups)
             + " | clean pages flagged | high issues per 10 clean screenshots | reviews | cost |",
             "|---|---|---|" + "---|" * len(groups) + "---|---|---|---|"]
    for cond in CONDITIONS:
        rs = [r for r in rows if r["condition"] == cond]
        if not rs:
            continue
        bad = [r for r in rs if r["defect"]]
        clean = [r for r in rs if not r["defect"]]
        hits = [r for r in bad if r["hit"] is not None]
        shots = sum(r["shots"] for r in clean)
        highs = sum(r["n_high"] for r in clean)
        per10 = f"{10 * highs / shots:.1f}" if shots else "-"
        cost = sum(r["usage"].get("cost_usd", 0) for r in rs)
        cells = [cond, rate(sum(r["verdict"] == "fail" for r in bad), len(bad)),
                 rate(sum(bool(r["hit"]) for r in hits), len(hits))]
        for g in groups:
            sub = [r for r in bad if r["group"] == g]
            cells.append(rate(sum(r["verdict"] == "fail" for r in sub), len(sub)))
        cells += [rate(sum(r["verdict"] == "fail" for r in clean), len(clean)), per10, str(len(rs)), f"${cost:.2f}"]
        lines.append("| " + " | ".join(cells) + " |")
    tokens = sum(r["usage"].get("total_tokens", 0) for r in rows)
    lines += ["", f"{len(rows)} reviews, {tokens:,} tokens in total. \"Flagged\" = the critic reported at least one "
                  "high-severity issue. \"Defect named\" = one of its high issues mentions the planted defect "
                  "(keyword match)."]
    if args.pages:
        lines += ["", "| page | condition | flagged | named |", "|---|---|---|---|"]
        for page in sorted({r["page"] for r in rows}):
            for cond in CONDITIONS:
                rs = [r for r in rows if r["page"] == page and r["condition"] == cond]
                if rs:
                    hit = [r for r in rs if r["hit"] is not None]
                    lines.append(f"| {page} | {cond} | {sum(r['verdict'] == 'fail' for r in rs)}/{len(rs)} | "
                                 f"{str(sum(bool(r['hit']) for r in hit)) + '/' + str(len(hit)) if hit else '-'} |")
    text = "\n".join(lines)
    print(text)
    out = WORK / f"table_{args.set}_{version}.md"
    out.write_text(text + "\n")
    print(f"\nwritten to {out}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "run", "table"):
        p = sub.add_parser(name)
        p.add_argument("--set", default="dev", choices=["dev", "bench", "all"])
        p.add_argument("--only", nargs="*", help="variant names, e.g. clean_kanban dev_kanban_title_invisible")
        p.add_argument("--port", type=int, default=3117, help="port for the app copies (not 3000: leaves dev servers alone)")
    sub.choices["build"].add_argument("--force", action="store_true", help="rebuild captures that already exist")
    sub.choices["build"].add_argument("--verbose", action="store_true", help="print the probe findings of each variant")
    run = sub.choices["run"]
    run.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    run.add_argument("--repeats", type=int, default=3)
    run.add_argument("--limit", type=int, default=0, help="make at most this many calls")
    run.add_argument("--dry-run", action="store_true", help="only count the calls that would be made")
    run.add_argument("--backend", default="bedrock", choices=["bedrock", "anthropic"],
                     help="bedrock (AWS_BEARER_TOKEN_BEDROCK) or the Claude API (WAA_ANTHROPIC_API_KEY); same model")
    sub.choices["table"].add_argument("--version", help="critic version to tabulate (default: the current one)")
    sub.choices["table"].add_argument("--pages", action="store_true", help="add one row per page")
    sub.add_parser("freeze").add_argument("--force", action="store_true", help="replace an earlier freeze")
    args = ap.parse_args(argv)

    def log(msg: str):
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    {"build": cmd_build, "run": cmd_run, "table": cmd_table, "freeze": cmd_freeze}[args.cmd](args, log)


if __name__ == "__main__":
    main()
