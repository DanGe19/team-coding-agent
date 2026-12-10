#!/usr/bin/env python3
"""
Before/after gallery of the vision gate: what a page looked like when the agent first said it was
finished, and what it looked like at the last review, for every run the gate sent back at least once.

    python experiments/tools/make_gallery.py                 # -> experiments/runs/vision_results/gallery/
    python experiments/tools/make_gallery.py --out some/dir --runs park_waits__vision_haiku__r1

It reads each run's .waa/vision.json (the reviews and their issues) and the `screenshot` events in
.waa/events.jsonl (which picture shows which view, at which width, in which review), stitches the
tiles of a page together and writes one side-by-side picture per view and width, plus index.html.
Nothing is left out to make the gate look good: every run that was sent back is in, and a pair in
which nothing visible changed is shown and says so. Needs Pillow; makes no model calls.
"""
import argparse
import csv
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_RESULTS = ROOT / "experiments" / "runs" / "vision_results" / "results.csv"
DEFAULT_RUNS = ROOT / "experiments" / "runs"
DEFAULT_OUT = ROOT / "experiments" / "runs" / "vision_results" / "gallery"

SIDE_W = 640            # width of each half of a pair, in pixels
MAX_H = 1500            # a longer page is cut off here (after scaling)
HEAD_H = 34             # the strip with the two captions
GAP = 12
DIFF_LEVEL = 24         # a pixel counts as changed when a colour channel differs by more than this
FRAME_MAX = 0.7         # no frame when the changes are spread over more of the page than this
RED = (214, 40, 40)
FONTS = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]


def caption_font(size: int = 16):
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def read_events(run_dir: Path) -> List[Dict[str, Any]]:
    path = run_dir / ".waa" / "events.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def shots_by_check(run_dir: Path) -> Dict[int, Dict[Tuple[str, int], List[Path]]]:
    """{review number: {(view, width): [tile, ...] top to bottom}} from the screenshot events."""
    out: Dict[int, Dict[Tuple[str, int], List[Tuple[int, Path]]]] = {}
    for e in read_events(run_dir):
        if e.get("type") != "screenshot":
            continue
        d = e.get("data") or {}
        path = run_dir / str(d.get("path", ""))
        if not path.is_file():
            continue
        key = (str(d.get("view", "")), int(d.get("width") or 0))
        out.setdefault(int(d.get("check") or 0), {}).setdefault(key, []).append((int(d.get("tile") or 1), path))
    return {c: {k: [p for _, p in sorted(v)] for k, v in views.items()} for c, views in out.items()}


def stitch(tiles: List[Path]) -> Image.Image:
    images = [Image.open(p).convert("RGB") for p in tiles]
    page = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), "white")
    y = 0
    for i in images:
        page.paste(i, (0, y))
        y += i.height
    return page


def changed(before: Image.Image, after: Image.Image) -> Tuple[float, Optional[Tuple[int, int, int, int]]]:
    """(share of the page that changed, box around the changes) for two pages of the same width."""
    w, h = max(before.width, after.width), max(before.height, after.height)
    a, b = Image.new("RGB", (w, h), "white"), Image.new("RGB", (w, h), "white")
    a.paste(before, (0, 0))
    b.paste(after, (0, 0))
    mask = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > DIFF_LEVEL else 0)
    box = mask.getbbox()
    share = mask.histogram()[255] / float(w * h)
    if box and (box[2] - box[0]) * (box[3] - box[1]) > FRAME_MAX * w * h:
        box = None                          # the changes are all over the page: a frame would say nothing
    return share, box


def half(page: Image.Image, box) -> Image.Image:
    """One side of a pair: the page scaled to SIDE_W, cut at MAX_H, with the changed area outlined."""
    scale = SIDE_W / float(page.width)
    img = page.resize((SIDE_W, max(1, round(page.height * scale))), Image.LANCZOS)
    if box:
        x0, y0, x1, y1 = [round(v * scale) for v in box]
        ImageDraw.Draw(img).rectangle([max(0, x0 - 3), max(0, y0 - 3), min(SIDE_W - 1, x1 + 3),
                                       min(img.height - 1, y1 + 3)], outline=RED, width=2)
    return img.crop((0, 0, SIDE_W, min(img.height, MAX_H)))


def pair_image(before: Image.Image, after: Image.Image, left: str, right: str, box) -> Image.Image:
    a, b = half(before, box), half(after, box)
    h = max(a.height, b.height)
    canvas = Image.new("RGB", (SIDE_W * 2 + GAP, HEAD_H + h), (245, 245, 245))
    draw = ImageDraw.Draw(canvas)
    font = caption_font()
    draw.text((8, 8), left, fill=(30, 30, 30), font=font)
    draw.text((SIDE_W + GAP + 8, 8), right, fill=(30, 30, 30), font=font)
    canvas.paste(a, (0, HEAD_H))
    canvas.paste(b, (SIDE_W + GAP, HEAD_H))
    return canvas


def build_run(run_dir: Path, row: Dict[str, str], out_dir: Path) -> Optional[Dict[str, Any]]:
    """The gallery entry of one run, or None when the gate never sent it back."""
    path = run_dir / ".waa" / "vision.json"
    if not path.exists():
        return None
    vision = json.loads(path.read_text(encoding="utf-8"))
    history = vision.get("history") or []
    if not vision.get("rounds") or len(history) < 2:
        return None
    first, last = history[0], history[-1]
    shots = shots_by_check(run_dir)
    before, after = shots.get(int(first.get("check", 1)), {}), shots.get(int(last.get("check", len(history))), {})
    flagged = {i.get("view") for i in first.get("issues") or [] if i.get("view")}
    keys = [k for k in before if k in after and (not flagged or k[0] in flagged)]
    pairs = []
    for view, width in sorted(keys):
        a, b = stitch(before[(view, width)]), stitch(after[(view, width)])
        share, box = changed(a, b)
        name = f"{row['run_name']}__{view}_{width}.jpg"
        (out_dir / "img").mkdir(parents=True, exist_ok=True)
        pair_image(a, b, f"before: review {first.get('check', 1)}, {view} at {width} px",
                   f"after: review {last.get('check', len(history))}", box) \
            .save(out_dir / "img" / name, "JPEG", quality=82, optimize=True)
        pairs.append({"file": f"img/{name}", "view": view, "width": width, "changed": share,
                      "cut": max(a.height * SIDE_W / a.width, b.height * SIDE_W / b.width) > MAX_H})
    return {"run": row["run_name"], "target": row["target"], "row": row, "checks": len(history),
            "rounds": int(vision.get("rounds") or 0), "first": first, "last": last, "pairs": pairs}


# ------------------------------------------------------------------ the page

CSS = """
body{font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:0;background:#f6f6f4;color:#1d1d1b}
main{max-width:1340px;margin:0 auto;padding:24px 20px 60px}
h1{font-size:26px;margin:0 0 6px} h2{font-size:19px;margin:44px 0 6px;padding-top:18px;border-top:1px solid #d8d8d2}
p.lead{color:#555;margin:0 0 10px;max-width:900px}
.chips span{display:inline-block;background:#e9e9e4;border-radius:4px;padding:1px 8px;margin:0 6px 6px 0;font-size:13px}
.chips .good{background:#d9eedd} .chips .bad{background:#f5dcd9}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:8px 0 14px}
.cols h3{font-size:14px;margin:0 0 4px;color:#444} ul{margin:0;padding-left:18px} li{margin:0 0 5px}
code{background:#ececE6;padding:0 4px;border-radius:3px;font-size:13px}
figure{margin:0 0 22px} figcaption{font-size:13px;color:#444;margin:0 0 4px}
img{max-width:100%;height:auto;border:1px solid #cfcfc8;display:block}
.same{color:#9a5b00} nav a{margin-right:10px;font-size:13px;white-space:nowrap}
@media (max-width:800px){.cols{grid-template-columns:1fr}}
"""


def esc(x: Any) -> str:
    return html.escape(str(x if x is not None else ""))


def issue_list(issues: List[Dict[str, Any]], none: str) -> str:
    if not issues:
        return f"<p>{esc(none)}</p>"
    items = []
    for i in issues:
        where = " ".join(x for x in (f"[{esc(i.get('severity'))}]", esc(i.get("view")),
                                     f"<code>{esc(i.get('selector'))}</code>" if i.get("selector") else "") if x)
        items.append(f"<li>{where}: {esc(i.get('what'))}</li>")
    return "<ul>" + "".join(items) + "</ul>"


def chips(entry: Dict[str, Any]) -> str:
    row = entry["row"]
    out = [f"<span>sent back {entry['rounds']} time{'s' if entry['rounds'] != 1 else ''}</span>"]
    verdict = entry["last"].get("verdict") or "-"
    out.append(f"<span class=\"{'good' if verdict == 'pass' else 'bad'}\">last review: {esc(verdict)}</span>")
    vp, vf = int(float(row.get("visual_passed") or 0)), int(float(row.get("visual_failed") or 0))
    if vp or vf:
        ok = vp > 0 and vf == 0
        out.append(f"<span class=\"{'good' if ok else 'bad'}\">planted bug {'fixed' if ok else 'not fixed'} "
                   f"(hidden visual checks {vp}/{vf})</span>")
    hp, hf = int(float(row.get("hidden_passed") or 0)), int(float(row.get("hidden_failed") or 0))
    if hp or hf:
        out.append(f"<span>hidden functional tests {hp} passed, {hf} failed</span>")
    out.append(f"<span>{float(row.get('total_tokens') or 0) / 1e6:.2f}M tokens</span>")
    return "<div class=\"chips\">" + "".join(out) + "</div>"


def page(entries: List[Dict[str, Any]], n_vision: int) -> str:
    n_pairs = sum(len(e["pairs"]) for e in entries)
    same = sum(1 for e in entries for p in e["pairs"] if p["changed"] == 0)
    parts = ["<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
             "<title>Vision gate: before and after</title>", f"<style>{CSS}</style></head><body><main>",
             "<h1>Vision gate: before and after</h1>",
             f"<p class=\"lead\">{len(entries)} of {n_vision} vision runs were sent back at least once by the visual "
             f"review. For each of them: what the review reported, and the same page at the first review (left) and "
             f"at the last review (right). Only the views the first review complained about are shown. A red frame "
             f"marks the area that changed, unless the changes are all over the page. {n_pairs} pairs; in {same} of them nothing visible changed.</p>",
             "<nav>" + "".join(f"<a href=\"#{esc(e['run'])}\">{esc(e['run'])}</a>" for e in entries) + "</nav>"]
    for e in entries:
        parts.append(f"<h2 id=\"{esc(e['run'])}\">{esc(e['run'])}</h2>{chips(e)}")
        parts.append("<div class=\"cols\"><div><h3>Reported at the first review</h3>"
                     + issue_list(e["first"].get("issues") or [], "Nothing.") + "</div>"
                     + f"<div><h3>Still reported at the last review (review {esc(e['last'].get('check'))})</h3>"
                     + issue_list(e["last"].get("issues") or [], "Nothing: the page passed.") + "</div></div>")
        if not e["pairs"]:
            parts.append("<p class=\"same\">No screenshots of the same view exist for both reviews.</p>")
        for p in e["pairs"]:
            note = ("<span class=\"same\">nothing visible changed</span>" if p["changed"] == 0
                    else f"{p['changed'] * 100:.1f}% of the page changed")
            cut = "; long page, cut off at the bottom" if p["cut"] else ""
            parts.append(f"<figure><figcaption>{esc(p['view'])} at {p['width']} px: {note}{cut}</figcaption>"
                         f"<img loading=\"lazy\" src=\"{esc(p['file'])}\" alt=\"{esc(e['run'])}, {esc(p['view'])} at "
                         f"{p['width']} px, before and after\"></figure>")
    parts.append("</main></body></html>")
    return "\n".join(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--results", default=str(DEFAULT_RESULTS), help="results.csv of the experiment runner")
    ap.add_argument("--runs-dir", default=str(DEFAULT_RUNS))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--runs", nargs="*", default=None, help="only these run names")
    args = ap.parse_args(argv)
    with open(args.results, newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("status") == "done" and "vision" in r.get("setting", "")
                and str(r.get("llm_calls", "0")) not in ("", "0")]
    rows = list({r["run_name"]: r for r in rows}.values())
    if args.runs:
        rows = [r for r in rows if r["run_name"] in args.runs]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for row in rows:
        entry = build_run(Path(args.runs_dir) / row["run_name"], row, out_dir)
        if entry:
            entries.append(entry)
            print(f"{row['run_name']}: {len(entry['pairs'])} pairs, "
                  + ", ".join(f"{p['view']}@{p['width']} {p['changed'] * 100:.1f}%" for p in entry["pairs"]))
    (out_dir / "index.html").write_text(page(entries, len(rows)), encoding="utf-8")
    print(f"{len(entries)} runs, {sum(len(e['pairs']) for e in entries)} pairs -> {out_dir / 'index.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
