"""Charts and summary table for the long-term-memory learning curve.

    pip install matplotlib          # only needed for this script
    python experiments/plot_memory.py

Reads experiments/results/memory_curve.csv (rows with status "done" only) and writes
docs/results/memory_cost.png, docs/results/memory_curve.png, and prints the markdown tables used
in docs/MEMORY_RESULTS.md.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_COLOR = "#2a78d6"     # same blue as "single agent" in docs/RESULTS.md (memory off = that agent)
MEM_COLOR = "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def load(path: Path):
    rows = [r for r in csv.DictReader(open(path)) if r["status"] == "done"]
    for r in rows:
        r["step"] = int(r["step"])
        r["repeat"] = int(r["repeat"])
        r["cost"] = float(r["cost_usd"])
        r["tokens"] = int(r["total_tokens"])
        r["hp"] = int(r["hidden_passed"])
        r["ht"] = int(r["hidden_passed"]) + int(r["hidden_failed"])
        r["used"] = int(r["lessons_used"] or 0)
    return rows


def sequence(rows):
    return [t for _, t in sorted({(r["step"], r["target"]) for r in rows})]


def pairs(rows):
    """(baseline, memory) rows of the same task in the same repeat."""
    by = {(r["setting"], r["repeat"], r["target"]): r for r in rows}
    return [(by[("baseline", k, t)], by[("memory", k, t)])
            for (s, k, t) in sorted(by) if s == "baseline" and ("memory", k, t) in by]


def style(ax):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_cost(rows, out: Path):
    import matplotlib.pyplot as plt
    tasks = sequence(rows)
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    style(ax)
    w = 0.36
    for i, t in enumerate(tasks):
        for j, (setting, color, label) in enumerate([("baseline", BASE_COLOR, "memory off"),
                                                     ("memory", MEM_COLOR, "memory on")]):
            runs = [r["cost"] for r in rows if r["target"] == t and r["setting"] == setting]
            if not runs:
                continue
            x = i + (j - 0.5) * (w + 0.04)
            mean = sum(runs) / len(runs)
            ax.bar(x, mean, w, color=color, label=label if i == 0 else None)
            ax.scatter([x] * len(runs), runs, s=22, color="white", edgecolor=INK, linewidth=0.8, zorder=3)
            ax.text(x, max(runs) + 0.08, f"${mean:.2f}", ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(range(len(tasks)), tasks, color=INK)
    ax.set_ylabel("estimated cost per run (USD)", color=INK2)
    ax.set_title("Cost per run, memory off vs on (bars = mean, dots = single runs)", loc="left", color=INK)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def plot_curve(rows, out: Path):
    """Memory run cost relative to the mean memory-off cost of the same task, by step."""
    import matplotlib.pyplot as plt
    tasks = sequence(rows)
    base = defaultdict(list)
    for r in rows:
        if r["setting"] == "baseline":
            base[r["target"]].append(r["cost"])
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    style(ax)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.text(0.65, 0.4, "memory off (mean of its runs)", va="bottom", fontsize=9, color=INK2)
    markers = {1: "o", 2: "s"}
    for k in sorted({r["repeat"] for r in rows}):
        mem = sorted((r for r in rows if r["setting"] == "memory" and r["repeat"] == k and base[r["target"]]),
                     key=lambda r: r["step"])
        xs = [r["step"] for r in mem]
        ys = [100 * (r["cost"] / (sum(base[r["target"]]) / len(base[r["target"]])) - 1) for r in mem]
        ax.plot(xs, ys, color=MEM_COLOR, linewidth=2, marker=markers.get(k, "o"), markersize=8,
                markeredgecolor="white", markeredgewidth=1.5, label=f"memory on, repeat {k}")
        ax.text(xs[-1] + 0.08, ys[-1], f"repeat {k}", va="center", fontsize=9, color=INK)
    ax.set_xticks(range(1, len(tasks) + 1),
                  [f"{i}. {t}\n({lessons} lessons given)" for i, (t, lessons) in
                   enumerate(zip(tasks, store_sizes(rows, tasks)), start=1)], color=INK, fontsize=9)
    ax.set_xlim(0.6, len(tasks) + 0.7)
    ax.set_ylabel("cost vs memory-off mean (%)", color=INK2)
    ax.set_title("Learning curve: cost of each memory run relative to memory off on the same task",
                 loc="left", color=INK)
    ax.legend(frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def store_sizes(rows, tasks):
    """Lessons put in the prompt at each step (capped by memory.top_k)."""
    out = []
    for t in tasks:
        used = [r["used"] for r in rows if r["setting"] == "memory" and r["target"] == t]
        out.append(max(used) if used else 0)
    return out


def tables(rows):
    tasks = sequence(rows)
    by = {(r["setting"], r["repeat"], r["target"]): r for r in rows}
    cell = lambda r: f"{r['hp']}/{r['ht']} · ${r['cost']:.2f}" if r else "—"
    print("| step | task | lessons given | off, r1 | off, r2 | on, r1 | on, r2 |\n|---|---|---|---|---|---|---|")
    for i, t in enumerate(tasks, start=1):
        used = store_sizes(rows, [t])[0]
        print(f"| {i} | {t} | {used} | " + " | ".join(cell(by.get((s, k, t)))
              for s in ("baseline", "memory") for k in (1, 2)) + " |")
    print()
    print("| repeat | pairs | hidden passed, off | hidden passed, on | cost off | cost on | change | tokens change |"
          "\n|---|---|---|---|---|---|---|---|")
    ps = pairs(rows)
    for k in sorted({b["repeat"] for b, _ in ps}) + ["all"]:
        sel = [(b, m) for b, m in ps if k == "all" or b["repeat"] == k]
        tot = sum(b["ht"] for b, _ in sel)
        cb, cm = sum(b["cost"] for b, _ in sel), sum(m["cost"] for _, m in sel)
        tb, tm = sum(b["tokens"] for b, _ in sel), sum(m["tokens"] for _, m in sel)
        print(f"| {k} | {len(sel)} | {sum(b['hp'] for b, _ in sel)}/{tot} | {sum(m['hp'] for _, m in sel)}/{tot} "
              f"| ${cb:.2f} | ${cm:.2f} | {100 * (cm / cb - 1):+.1f} % | {100 * (tm / tb - 1):+.1f} % |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(ROOT / "experiments/results/memory_curve.csv"))
    ap.add_argument("--out-dir", default=str(ROOT / "docs/results"))
    ap.add_argument("--no-plots", action="store_true", help="print the tables only")
    args = ap.parse_args()
    rows = load(Path(args.csv))
    tables(rows)
    if not args.no_plots:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        plot_cost(rows, out / "memory_cost.png")
        plot_curve(rows, out / "memory_curve.png")
        print(f"\nwrote {out / 'memory_cost.png'} and {out / 'memory_curve.png'}")


if __name__ == "__main__":
    main()
