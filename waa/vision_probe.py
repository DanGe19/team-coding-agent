"""
Layout probe for the vision loop: facts about a rendered page that a picture shows poorly.

`PROBE_JS` runs inside the page (Playwright `page.evaluate`) and returns raw findings;
`summarize()` groups them into a short list that is handed to the visual critic.

What it measures (all generic, nothing is specific to one app):
  overlap        two elements of the same kind (same tag + first class) cover each other
  covered        text or a control is hidden under another element (hit-tested, so z-order counts)
  h-overflow     the page is wider than the viewport (content only reachable by scrolling sideways)
  clipped        text or a control is cut off by a container with overflow hidden
  text-spill     text runs outside the box it is drawn in
  low-contrast   text that is nearly invisible against its background (contrast below 2.0)

Runtime errors (uncaught exceptions, console errors, failed requests) are collected by
`waa.vision.capture` from browser events and use the same finding shape.
Content below the fold is normal and never reported.
"""
from typing import Any, Dict, List

# Text is reported as nearly invisible below this contrast ratio. This is not the WCAG 4.5 bar:
# pastel palettes that the chat_room and tetris specs ask for fail WCAG on clean pages.
MIN_CONTRAST = 2.0

PROBE_JS = r"""
(opts) => {
  const MIN_CONTRAST = opts.minContrast;
  const TOL = 2;
  window.scrollTo(0, 0);
  const VW = document.documentElement.clientWidth || window.innerWidth;
  const VH = window.innerHeight;
  const findings = [];
  const add = (f) => { if (findings.length < 600) findings.push(f); };
  const round = Math.round;

  // ------------------------------------------------------------ helpers
  const styleCache = new WeakMap();
  const S = (el) => { let s = styleCache.get(el); if (!s) { s = getComputedStyle(el); styleCache.set(el, s); } return s; };

  const parseColor = (str) => {
    const m = /^rgba?\(([^)]+)\)$/.exec((str || '').trim());
    if (!m) return null;
    const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(Number);
    if (p.length < 3 || p.some(Number.isNaN)) return null;
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const blend = (top, bottom) => ({
    r: top.r * top.a + bottom.r * (1 - top.a), g: top.g * top.a + bottom.g * (1 - top.a),
    b: top.b * top.a + bottom.b * (1 - top.a), a: 1 });
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const hex = (c) => '#' + [c.r, c.g, c.b].map((v) => round(v).toString(16).padStart(2, '0')).join('');

  // rectangle in page coordinates
  const rectOf = (r) => ({ x: r.left + window.scrollX, y: r.top + window.scrollY,
                           r: r.right + window.scrollX, b: r.bottom + window.scrollY, w: r.width, h: r.height });
  const paddingBox = (el) => {
    const r = el.getBoundingClientRect();
    const x = r.left + window.scrollX + el.clientLeft, y = r.top + window.scrollY + el.clientTop;
    return { x, y, r: x + el.clientWidth, b: y + el.clientHeight };
  };

  const isVisible = (el) => {
    const s = S(el);
    if (s.display === 'none' || s.visibility !== 'visible') return false;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    let o = 1;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) { o *= parseFloat(S(e).opacity); if (o < 0.05) return false; }
    return true;
  };

  const REPLACED = new Set(['IMG', 'CANVAS', 'VIDEO', 'INPUT', 'SELECT', 'TEXTAREA', 'BUTTON', 'IFRAME']);
  const isPainted = (el) => {
    const s = S(el);
    const bg = parseColor(s.backgroundColor);
    if (bg && bg.a > 0.1) return true;
    if (s.backgroundImage && s.backgroundImage !== 'none') return true;
    for (const side of ['Top', 'Right', 'Bottom', 'Left']) {
      if (parseFloat(s['border' + side + 'Width']) > 0 && s['border' + side + 'Style'] !== 'none') {
        const c = parseColor(s['border' + side + 'Color']);
        if (!c || c.a > 0.1) return true;
      }
    }
    return REPLACED.has(el.tagName) || el.tagName.toLowerCase() === 'svg';
  };

  const ownTextNodes = (el) => [...el.childNodes].filter((n) => n.nodeType === 3 && n.nodeValue.trim().length > 0);
  const glyphRects = (el) => {
    const out = [];
    for (const node of ownTextNodes(el)) {
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const r of range.getClientRects()) if (r.width >= 1 && r.height >= 1) out.push(rectOf(r));
    }
    return out;
  };

  const isPinned = (el) => {   // fixed or sticky boxes move with the scroll position; never judged
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const p = S(e).position;
      if (p === 'fixed' || p === 'sticky') return true;
    }
    return false;
  };

  const sig = (el) => el.tagName.toLowerCase() + (el.classList.length ? '.' + el.classList[0] : '');
  const part = (e) => {
    if (e.id) return '#' + CSS.escape(e.id);
    let s = e.classList.length ? [...e.classList].slice(0, 2).map((c) => '.' + CSS.escape(c)).join('') : e.tagName.toLowerCase();
    for (const a of e.attributes) {
      if (a.name.startsWith('data-') && a.value && a.value.length <= 40) { s += '[' + a.name + '="' + a.value + '"]'; return s; }
    }
    if (!e.classList.length && e.parentElement) {
      const same = [...e.parentElement.children].filter((c) => c.tagName === e.tagName);
      if (same.length > 1) s += ':nth-of-type(' + (same.indexOf(e) + 1) + ')';
    }
    return s;
  };
  const desc = (el) => {
    const parts = [part(el)];
    let p = el.parentElement;
    for (let depth = 0; p && p !== document.body && p !== document.documentElement && depth < 2 && !el.id; depth++) {
      parts.unshift(part(p));
      if (p.id) break;
      p = p.parentElement;
    }
    return parts.join(' ');
  };
  const snippet = (t) => { t = t.replace(/\s+/g, ' ').trim(); return t.length > 40 ? t.slice(0, 37) + '...' : t; };

  // ------------------------------------------------------------ collect
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION', 'OPTGROUP', 'BR', 'HR', 'WBR']);
  const INTERACTIVE = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [onclick]';
  const items = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (SKIP.has(el.tagName) || el.ownerSVGElement) continue;
    if (!isVisible(el)) continue;
    const text = ownTextNodes(el).map((n) => n.nodeValue).join(' ');
    items.push({ el, r: rectOf(el.getBoundingClientRect()), text: snippet(text), hasText: text.trim().length > 0,
                 control: el.matches(INTERACTIVE), painted: isPainted(el), pinned: isPinned(el) });
  }
  const texts = items.filter((it) => it.hasText);
  for (const it of texts) it.glyphs = glyphRects(it.el);

  // ------------------------------------------------------------ 1. page wider than the viewport
  const docW = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
  const docH = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight);
  if (docW > VW + TOL) {
    const over = items.filter((it) => !it.pinned && it.r.r > VW + TOL);
    const outer = over.filter((it) => {
      const p = it.el.parentElement;
      return !p || p === document.body || p.getBoundingClientRect().right + window.scrollX <= VW + TOL;
    });
    const off = over.filter((it) => (it.hasText || it.control) && it.r.x >= VW - TOL);
    const lead = outer[0] || over[0];
    add({ kind: 'h-overflow', selector: lead ? desc(lead.el) : 'body', sig: 'page', y: lead ? lead.r.y : 0,
          detail: 'the page is ' + docW + 'px wide in a ' + VW + 'px viewport, so ' + (docW - VW) +
                  'px can only be reached by scrolling sideways' +
                  (outer.length ? '; widest offenders: ' + outer.slice(0, 3).map((it) => desc(it.el) + ' (x ' +
                    round(it.r.x) + '..' + round(it.r.r) + ')').join(', ') : '') +
                  (off.length ? '; ' + off.length + ' text or control element(s) lie entirely off-screen to the right, e.g. ' +
                    off.slice(0, 2).map((it) => desc(it.el)).join(', ') : '') });
  }

  // ------------------------------------------------------------ 2. clipped by a container / text outside its box
  // Returns the nearest ancestor (or the element itself when includeSelf) that cuts the rectangle.
  const clipOf = (el, g, includeSelf) => {
    for (let a = includeSelf ? el : el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const s = S(a);
      const ox = s.overflowX, oy = s.overflowY;
      if (ox === 'visible' && oy === 'visible') continue;
      const pb = paddingBox(a);
      const dx = Math.max(pb.x - g.x, g.r - pb.r, 0), dy = Math.max(pb.y - g.y, g.b - pb.b, 0);
      const cutX = dx > 3, cutY = dy > 4;
      if (!cutX && !cutY) continue;
      const scrollable = (cutX && (ox === 'auto' || ox === 'scroll')) || (cutY && (oy === 'auto' || oy === 'scroll'));
      if (scrollable) return null;                       // reachable by scrolling inside the container
      const ellipsis = cutX && !cutY && s.textOverflow === 'ellipsis';
      const clamp = cutY && !cutX && s.webkitLineClamp && s.webkitLineClamp !== 'none';
      if (ellipsis || clamp) return null;                // deliberate truncation
      return { by: a, dx: cutX ? dx : 0, dy: cutY ? dy : 0 };
    }
    return null;
  };
  const paintedBox = (el) => {       // nearest ancestor-or-self that draws a box, unless placed freely
    for (let a = el; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      const pos = S(a).position;
      if (isPainted(a)) return a;
      if (pos === 'absolute' || pos === 'fixed') return null;
    }
    return null;
  };
  for (const it of texts) {
    if (it.pinned || !it.glyphs.length) continue;
    let clip = null;
    for (const g of it.glyphs.slice(0, 6)) { clip = clipOf(it.el, g, true); if (clip) break; }
    if (clip) {
      add({ kind: 'clipped', selector: desc(it.el), other: desc(clip.by), sig: sig(it.el), osig: sig(clip.by), text: it.text, y: it.r.y,
            detail: 'text is cut off by ' + desc(clip.by) + ' (' +
                    [clip.dx ? round(clip.dx) + 'px hidden horizontally' : '', clip.dy ? round(clip.dy) + 'px hidden vertically' : '']
                      .filter(Boolean).join(', ') + ')' });
      continue;
    }
    const box = paintedBox(it.el);
    if (!box) continue;
    const b = rectOf(box.getBoundingClientRect());
    let dx = 0, dy = 0;
    for (const g of it.glyphs.slice(0, 6)) {
      dx = Math.max(dx, b.x - g.x, g.r - b.r);
      dy = Math.max(dy, b.y - g.y, g.b - b.b);
    }
    if (dx > 3 || dy > 5) {
      add({ kind: 'text-spill', selector: desc(it.el), other: desc(box), sig: sig(it.el), osig: sig(box), text: it.text, y: it.r.y,
            detail: 'text runs ' + [dx > 3 ? round(dx) + 'px past the side' : '', dy > 5 ? round(dy) + 'px past the top or bottom' : '']
                      .filter(Boolean).join(' and ') + ' of ' + desc(box) });
    }
  }
  for (const it of items) {
    if (!it.control || it.pinned) continue;
    const clip = clipOf(it.el, it.r, false);
    if (clip) add({ kind: 'clipped', selector: desc(it.el), other: desc(clip.by), sig: sig(it.el), osig: sig(clip.by), text: it.text, y: it.r.y,
                    detail: 'control is cut off by ' + desc(clip.by) + ' (' + round(Math.max(clip.dx, clip.dy)) + 'px hidden)' });
  }

  // ------------------------------------------------------------ 3. nearly invisible text
  const backgroundBehind = (el) => {
    const layers = [];
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const s = S(e);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;    // gradient or picture: unknown
      const c = parseColor(s.backgroundColor);
      if (!c) return null;
      if (c.a > 0) layers.push(c);
      if (c.a >= 1) break;
    }
    let base = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
    return base;
  };
  for (const it of texts) {
    if (!it.glyphs.length) continue;
    if (it.el.closest(':disabled, [disabled], [aria-disabled="true"]')) continue;
    const fg0 = parseColor(S(it.el).color);
    const bg = backgroundBehind(it.el);
    if (!fg0 || !bg) continue;
    let opacity = 1;
    for (let e = it.el; e && e.nodeType === 1; e = e.parentElement) opacity *= parseFloat(S(e).opacity);
    const fg = blend({ r: fg0.r, g: fg0.g, b: fg0.b, a: fg0.a * opacity }, bg);
    const ratio = contrast(fg, bg);
    if (ratio < MIN_CONTRAST) {
      add({ kind: 'low-contrast', selector: desc(it.el), sig: sig(it.el), text: it.text, y: it.r.y,
            detail: 'text colour ' + hex(fg) + ' on background ' + hex(bg) + ' (contrast ' + ratio.toFixed(2) + ':1)' });
    }
  }

  // ------------------------------------------------------------ 4. same-kind elements on top of each other
  const LAYERED = new Set(['CANVAS', 'IMG', 'VIDEO']);
  const groups = new Map();
  for (const it of items) {
    if (!(it.control || it.painted) || it.pinned || it.r.w * it.r.h < 16) continue;
    if (LAYERED.has(it.el.tagName) || it.el.tagName.toLowerCase() === 'svg') continue;   // stacking these is a normal technique
    const k = sig(it.el);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(it);
  }
  for (const [k, list] of groups) {
    if (list.length < 2) continue;
    list.sort((a, b) => a.r.x - b.r.x);
    for (let i = 0; i < list.length; i++) {
      for (let j = i + 1; j < list.length && list[j].r.x < list[i].r.r - 1; j++) {
        const a = list[i], b = list[j];
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        const iw = Math.min(a.r.r, b.r.r) - Math.max(a.r.x, b.r.x), ih = Math.min(a.r.b, b.r.b) - Math.max(a.r.y, b.r.y);
        if (iw < 2 || ih < 2) continue;
        const share = (iw * ih) / Math.min(a.r.w * a.r.h, b.r.w * b.r.h);
        if (share < 0.1) continue;
        add({ kind: 'overlap', selector: desc(a.el), other: desc(b.el), sig: k, osig: k, text: a.text, y: Math.max(a.r.y, b.r.y),
              detail: desc(a.el) + ' and ' + desc(b.el) + ' overlap by ' + round(share * 100) + '% of the smaller one (' +
                      round(iw) + 'x' + round(ih) + 'px at x=' + round(Math.max(a.r.x, b.r.x)) + ', y=' + round(Math.max(a.r.y, b.r.y)) + ')' });
      }
    }
  }

  // ------------------------------------------------------------ 5. text or controls hidden under something else
  const maxScroll = Math.max(0, docH - VH);
  const pointCut = (el, px, py) => {      // the point is outside a clipping ancestor: scrolled away, not covered
    for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const s = S(a);
      if (s.overflowX === 'visible' && s.overflowY === 'visible') continue;
      const pb = paddingBox(a);
      if (px < pb.x || px > pb.r || py < pb.y || py > pb.b) return true;
    }
    return false;
  };
  const topAt = (px, py) => {
    const want = Math.max(0, Math.min(py - VH / 2, maxScroll));
    if (py - window.scrollY < 4 || py - window.scrollY > VH - 4) window.scrollTo(0, want);
    const cy = py - window.scrollY;
    if (cy < 0 || cy >= VH) return null;
    return document.elementFromPoint(px - window.scrollX, cy);
  };
  const coverer = (el, top, px, py) => {  // the element that really hides the point, or null
    if (!top || top === el || el.contains(top) || top.contains(el)) return null;
    if (isPinned(top)) return null;
    for (let a = top; a && !a.contains(el); a = a.parentElement) {
      if (isPainted(a)) return a;
      const own = glyphRects(a);
      if (own.some((g) => px >= g.x - 1 && px <= g.r + 1 && py >= g.y - 1 && py <= g.b + 1)) return a;
    }
    return null;                          // only transparent boxes lie over the point
  };
  const samplesOf = (it) => {
    const pts = [];
    if (it.hasText && it.glyphs.length) {
      const g = it.glyphs, pick = g.length <= 3 ? g : [g[0], g[Math.floor(g.length / 2)], g[g.length - 1]];
      for (const r of pick) {
        const fr = r.w < 12 ? [0.5] : [0.1, 0.3, 0.5, 0.7, 0.9];
        for (const f of fr) pts.push([r.x + r.w * f, r.y + r.h / 2]);
      }
    } else if (it.control) {
      for (const [fx, fy] of [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]]) pts.push([it.r.x + it.r.w * fx, it.r.y + it.r.h * fy]);
    }
    return pts;
  };
  const targets = items.filter((it) => (it.hasText || it.control) && !it.pinned && S(it.el).pointerEvents !== 'none')
                       .sort((a, b) => a.r.y - b.r.y);
  for (const it of targets) {
    let hit = 0, n = 0, by = null;
    for (const [px, py] of samplesOf(it)) {
      if (px < 0 || px >= VW || py < 0 || py >= docH) continue;
      if (pointCut(it.el, px, py)) continue;
      const top = topAt(px, py);
      if (top === null) continue;
      n++;
      const c = coverer(it.el, top, px, py);
      if (c) { hit++; by = by || c; }
    }
    if (hit > 0) {
      add({ kind: 'covered', selector: desc(it.el), other: desc(by), sig: sig(it.el), osig: sig(by), text: it.text, y: it.r.y,
            detail: (it.hasText ? 'text' : 'control') + ' is hidden under ' + desc(by) + ' at ' + hit + ' of ' + n + ' sampled points' });
    }
  }
  window.scrollTo(0, 0);

  return { findings, page: { width: docW, height: docH, viewportWidth: VW, viewportHeight: VH },
           counts: { elements: items.length, texts: texts.length, controls: items.filter((it) => it.control).length } };
}
"""


def summarize(raw: List[Dict[str, Any]], max_groups: int = 12, examples: int = 2) -> List[Dict[str, Any]]:
    """Group raw findings by kind and by the kind of elements involved.

    Eleven markers piled on each other are 55 overlapping pairs; the critic gets one line:
    how many, and the first couple as examples.
    """
    groups: Dict[tuple, Dict[str, Any]] = {}
    for f in raw:
        key = (f.get("kind"), f.get("view"), f.get("width"), f.get("sig", ""), f.get("osig", ""))
        g = groups.get(key)
        if g is None:
            g = groups[key] = {"kind": f.get("kind"), "view": f.get("view"), "width": f.get("width"),
                               "count": 0, "selector": f.get("selector"), "other": f.get("other"),
                               "text": f.get("text", ""), "tile": f.get("tile"), "details": []}
        g["count"] += 1
        if len(g["details"]) < examples:
            g["details"].append(f.get("detail", ""))
    out = sorted(groups.values(), key=lambda g: (str(g["view"]), g["width"] or 0, g["kind"] or ""))
    return out[:max_groups]


def format_findings(findings: List[Dict[str, Any]]) -> str:
    """Findings as plain lines for a prompt. Empty string when there are none."""
    lines = []
    for g in findings:
        where = " ".join(x for x in [g.get("view") or "", f"{g['width']}px" if g.get("width") else "",
                                     f"tile {g['tile']}" if g.get("tile") else ""] if x)
        text = f' "{g["text"]}"' if g.get("text") else ""
        more = f" (and {g['count'] - len(g['details'])} more like this)" if g["count"] > len(g["details"]) else ""
        lines.append(f"- [{g['kind']}] {where}: {g.get('selector') or ''}{text}: " + "; ".join(g["details"]) + more)
    return "\n".join(lines)
