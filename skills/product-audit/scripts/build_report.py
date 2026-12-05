#!/usr/bin/env python3
"""
build_report.py - turn an audit.json + screenshots into a slide-style audit report.

Outputs (next to audit.json unless --out is given):
  report.html   self-contained (fonts linked, images embedded)
  report.pdf    16:9 pages, printed with headless Chrome / Chromium / Edge
  pages/NN.png  optional per-page previews (--png) for visual self-review

Usage:
  python3 build_report.py init  <dir>                 # scaffold an audit folder
  python3 build_report.py check <audit.json>          # validate only
  python3 build_report.py build <audit.json> [--out DIR] [--png] [--no-pdf]
                                [--chrome PATH] [--offline]

Pure standard library. Annotation coordinates are in SOURCE IMAGE PIXELS
(the pixel grid of the PNG/JPEG file), so they stay correct whatever size the
screenshot is drawn at on the page.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE_W, PAGE_H = 960, 540
MARGIN_X = 30
FOOTER_H = 44
RED = "#E5484D"
GREEN = "#16A34A"

SEVERITIES = {
    # key: (pill label, css class, rank for sorting)
    "critical": ("Critical", "sev-critical", 0),
    "major": ("Major", "sev-major", 1),
    "gap": ("Capability gap", "sev-gap", 2),
    "minor": ("Minor", "sev-minor", 3),
    "polish": ("Polish", "sev-polish", 4),
}
SEV_PLURAL = {
    "critical": "critical",
    "major": "major",
    "gap": "capability gaps",
    "minor": "minor",
    "polish": "polish group",
}

# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

class AuditError(Exception):
    pass


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def inline(s) -> str:
    """Escape text, then allow `code`, **bold** and line breaks (\\n)."""
    t = esc(s)
    t = re.sub(r"`([^`]+)`", r'<code>\1</code>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t.replace("\n", "<br>")


def image_size(path: Path) -> tuple[int, int]:
    with open(path, "rb") as f:
        head = f.read(32)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", head[16:24])
            return int(w), int(h)
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                b = f.read(1)
                while b and b != b"\xff":
                    b = f.read(1)
                while b == b"\xff":
                    b = f.read(1)
                if not b:
                    break
                marker = b[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                              0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    f.read(3)
                    h, w = struct.unpack(">HH", f.read(4))
                    return int(w), int(h)
                seg = f.read(2)
                if len(seg) < 2:
                    break
                f.seek(struct.unpack(">H", seg)[0] - 2, 1)
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            raise AuditError(f"{path}: WEBP is not supported, save screenshots as PNG")
    raise AuditError(f"{path}: not a PNG or JPEG file")


def data_uri(path: Path) -> str:
    mime = "image/png" if path.suffix.lower() == ".png" else (
        "image/svg+xml" if path.suffix.lower() == ".svg" else "image/jpeg")
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def est_lines(text: str, width_px: float, px_per_char: float) -> int:
    if not text:
        return 0
    total = 0
    for para in str(text).split("\n"):
        total += max(1, math.ceil(len(para) * px_per_char / max(width_px, 1)))
    return total


# --------------------------------------------------------------------------- #
# loading & validation
# --------------------------------------------------------------------------- #

def load_audit(path: Path) -> tuple[dict, list[str]]:
    """Return (audit, warnings). Raises AuditError on hard errors."""
    try:
        audit = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise AuditError(f"{path}: invalid JSON: {e}")
    base = path.parent
    warn: list[str] = []
    errs: list[str] = []

    meta = audit.setdefault("meta", {})
    if not meta.get("product"):
        errs.append("meta.product is required")
    findings = audit.setdefault("findings", [])
    if not findings:
        warn.append("no findings: the report will only have cover, working and fix pages")

    def check_shots(where: str, block: dict):
        nums_in_shots = set()
        for si, shot in enumerate(block.get("shots", []) or []):
            loc = f"{where}.shots[{si}]"
            src = shot.get("src")
            if not src:
                errs.append(f"{loc}: missing src")
                continue
            p = (base / src)
            if not p.exists():
                errs.append(f"{loc}: file not found: {src}")
                continue
            try:
                W, H = image_size(p)
            except AuditError as e:
                errs.append(str(e))
                continue
            shot["_path"], shot["_W"], shot["_H"] = p, W, H
            crop = shot.get("crop") or [0, 0, W, H]
            if len(crop) != 4 or crop[2] <= 0 or crop[3] <= 0:
                errs.append(f"{loc}: crop must be [x, y, width, height]")
                continue
            if crop[0] < 0 or crop[1] < 0 or crop[0] + crop[2] > W + 1 or crop[1] + crop[3] > H + 1:
                warn.append(f"{loc}: crop {crop} goes outside the {W}x{H} image")
            shot["_crop"] = crop
            for ai, a in enumerate(shot.get("annotations", []) or []):
                aloc = f"{loc}.annotations[{ai}]"
                t = a.get("type", "box")
                if t not in ("box", "highlight", "redact", "arrow", "badge", "label"):
                    errs.append(f"{aloc}: unknown type '{t}'")
                    continue
                pts = []
                if t in ("box", "highlight", "redact"):
                    r = a.get("rect")
                    if not r or len(r) != 4:
                        errs.append(f"{aloc}: '{t}' needs rect [x, y, width, height]")
                        continue
                    pts = [(r[0], r[1]), (r[0] + r[2], r[1] + r[3])]
                elif t == "arrow":
                    if not a.get("from") or not a.get("to"):
                        errs.append(f"{aloc}: arrow needs from [x, y] and to [x, y]")
                        continue
                    pts = [tuple(a["from"]), tuple(a["to"])]
                else:
                    if not a.get("at"):
                        errs.append(f"{aloc}: '{t}' needs at [x, y]")
                        continue
                    pts = [tuple(a["at"])]
                cx, cy, cw, ch = crop
                for (x, y) in pts:
                    if x < cx - 2 or y < cy - 2 or x > cx + cw + 2 or y > cy + ch + 2:
                        warn.append(f"{aloc}: point ({x}, {y}) is outside the visible crop {crop}")
                        break
                if a.get("n") is not None:
                    nums_in_shots.add(int(a["n"]))
        if block.get("shots"):
            note_nums = {int(n["n"]) for n in block.get("notes", []) if n.get("n") is not None}
            panel_nums = {int(i["n"]) for i in (block.get("panel") or {}).get("items", []) if i.get("n") is not None}
            panel_nums |= {int(s["n"]) for s in block.get("shots", []) if s.get("n") is not None}
            for n in sorted(nums_in_shots - note_nums - panel_nums):
                warn.append(f"{where}: marker {n} on a screenshot has no matching note")
            for n in sorted(note_nums - nums_in_shots):
                warn.append(f"{where}: note {n} has no marker on any screenshot")

    for fi, f in enumerate(findings):
        loc = f"findings[{fi}]"
        if not f.get("title"):
            errs.append(f"{loc}: title is required")
        sev = f.get("severity", "polish")
        if sev not in SEVERITIES:
            errs.append(f"{loc}: severity must be one of {', '.join(SEVERITIES)}")
        if len(f.get("stats", [])) > 4:
            warn.append(f"{loc}: more than 4 stat cards; only the first 4 are shown")
        if len(f.get("notes", [])) > 5:
            warn.append(f"{loc}: more than 5 notes is crowded; move extras to a panel")
        if len(f.get("title", "")) > 75:
            warn.append(f"{loc}: title is {len(f['title'])} chars; aim for under 60")
        if not f.get("shots"):
            warn.append(f"{loc}: no screenshot. Every finding should carry visual proof")
        if len(f.get("shots", []) or []) > 3:
            warn.append(f"{loc}: more than 3 screenshots on one page; split the finding")
        check_shots(loc, f)

    if audit.get("working"):
        check_shots("working", audit["working"])

    if errs:
        raise AuditError("audit.json has errors:\n  - " + "\n  - ".join(errs))
    return audit, warn


# --------------------------------------------------------------------------- #
# rendering pieces
# --------------------------------------------------------------------------- #

def stat_cards(stats, dark=False) -> str:
    out = []
    for s in (stats or [])[:4]:
        tone = s.get("tone", "")
        cls = f"stat tone-{esc(tone)}" if tone else "stat"
        out.append(
            f'<div class="{cls}"><div class="stat-v">{inline(s.get("value", ""))}</div>'
            f'<div class="stat-l">{inline(s.get("label", ""))}</div></div>')
    return f'<div class="stats{" stats-dark" if dark else ""}">{"".join(out)}</div>' if out else ""


def sev_pill(sev: str) -> str:
    label, cls, _ = SEVERITIES.get(sev, SEVERITIES["polish"])
    return f'<span class="pill {cls}">{esc(label)}</span>'


def badge_svg(x, y, n, color) -> str:
    return (f'<g class="badge"><circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
            f'<text x="{x:.1f}" y="{y + 3.6:.1f}" text-anchor="middle">{esc(n)}</text></g>')


def render_shot(shot: dict, max_w: float, max_h: float, color: str, uid: str,
                header: str | None = None) -> tuple[str, float, float]:
    """Return (html, display_w, display_h) for one annotated screenshot."""
    W, H = shot["_W"], shot["_H"]
    cx, cy, cw, ch = shot["_crop"]
    max_scale = float(shot.get("max_scale", 1.25))
    s = min(max_w / cw, max_h / ch, max_scale)
    dw, dh = cw * s, ch * s

    def P(x, y):
        return ((x - cx) * s, (y - cy) * s)

    def clamp_badge(x, y):
        return (min(max(x, 10), dw - 10), min(max(y, 10), dh - 10))

    parts = [
        f'<svg class="shot-svg" width="{dw:.1f}" height="{dh:.1f}" viewBox="0 0 {dw:.1f} {dh:.1f}" '
        f'xmlns="http://www.w3.org/2000/svg">',
        f'<defs><clipPath id="clip{uid}"><rect width="{dw:.1f}" height="{dh:.1f}" rx="7"/></clipPath></defs>',
        f'<g clip-path="url(#clip{uid})">',
        f'<image href="{data_uri(shot["_path"])}" x="{-cx * s:.1f}" y="{-cy * s:.1f}" '
        f'width="{W * s:.1f}" height="{H * s:.1f}" preserveAspectRatio="none"/>',
    ]
    badges = []
    for a in shot.get("annotations", []) or []:
        t = a.get("type", "box")
        col = a.get("color", color)
        if col == "red":
            col = RED
        elif col == "green":
            col = GREEN
        if t in ("box", "highlight", "redact"):
            x, y, w, h = a["rect"]
            pad = float(a.get("pad", 3))
            (x1, y1), (x2, y2) = P(x, y), P(x + w, y + h)
            x1 -= pad; y1 -= pad; x2 += pad; y2 += pad
            if t == "redact":
                parts.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{x2 - x1:.1f}" height="{y2 - y1:.1f}" '
                             f'rx="3" fill="#1F2328"/>')
                if a.get("text"):
                    parts.append(f'<text class="redact-t" x="{(x1 + x2) / 2:.1f}" y="{(y1 + y2) / 2 + 3:.1f}" '
                                 f'text-anchor="middle">{esc(a["text"])}</text>')
                continue
            fill_op = 0.16 if t == "highlight" else 0.05
            sw = 0 if t == "highlight" else 2
            parts.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{x2 - x1:.1f}" height="{y2 - y1:.1f}" rx="4" '
                         f'fill="{col}" fill-opacity="{fill_op}" stroke="{col}" stroke-width="{sw}"/>')
            if a.get("n") is not None:
                pos = a.get("badge", "tl")
                bx = {"tl": x1, "bl": x1, "tr": x2, "br": x2, "l": x1, "r": x2}.get(pos, x1)
                by = {"tl": y1, "tr": y1, "bl": y2, "br": y2, "l": (y1 + y2) / 2, "r": (y1 + y2) / 2}.get(pos, y1)
                badges.append(badge_svg(*clamp_badge(bx, by), a["n"], col))
        elif t == "arrow":
            (x1, y1), (x2, y2) = P(*a["from"]), P(*a["to"])
            L = math.hypot(x2 - x1, y2 - y1) or 1
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            head, half = 11.0, 6.0
            bx, by = x2 - ux * head, y2 - uy * head
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="#fff" '
                         f'stroke-width="5.5" stroke-linecap="round" opacity="0.85"/>')
            parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{col}" '
                         f'stroke-width="2.6" stroke-linecap="round"/>')
            parts.append(f'<polygon points="{x2:.1f},{y2:.1f} {bx - uy * half:.1f},{by + ux * half:.1f} '
                         f'{bx + uy * half:.1f},{by - ux * half:.1f}" fill="{col}" stroke="#fff" stroke-width="1" '
                         f'stroke-linejoin="round"/>')
            if a.get("n") is not None:
                badges.append(badge_svg(*clamp_badge(x1, y1), a["n"], col))
        elif t == "badge":
            badges.append(badge_svg(*clamp_badge(*P(*a["at"])), a.get("n", "!"), col))
        elif t == "label":
            x, y = P(*a["at"])
            text = str(a.get("text", ""))
            w = len(text) * 5.9 + 14
            x = min(max(x, 2), dw - w - 2)
            y = min(max(y, 2), dh - 20)
            parts.append(f'<g class="label"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="18" rx="4" '
                         f'fill="{col}"/><text x="{x + 7:.1f}" y="{y + 12.5:.1f}">{esc(text)}</text></g>')
    parts.append("</g>")
    parts.extend(badges)
    parts.append("</svg>")
    head = f'<div class="shot-cap">{header}</div>' if header else ""
    return (f'<figure class="shot" style="width:{dw + 12:.1f}px">{head}<div class="shot-frame">'
            f'{"".join(parts)}</div></figure>', dw + 12, dh + 12)


def notes_html(notes, check=None, color_cls="") -> str:
    if not notes and not check:
        return ""
    items = []
    for n in notes or []:
        num = n.get("n")
        b = f'<span class="nb {color_cls}">{esc(num)}</span>' if num is not None else '<span class="nb nb-dot"></span>'
        items.append(f'<div class="note">{b}<div>{inline(n.get("text", ""))}</div></div>')
    if check:
        items.append(f'<div class="note note-check"><span class="check">Check</span><div>{inline(check)}</div></div>')
    cols = min(len(items), 4)
    return f'<div class="notes" style="grid-template-columns:repeat({cols},1fr)">{"".join(items)}</div>'


def notes_height(notes, check) -> float:
    items = [n.get("text", "") for n in (notes or [])] + ([check] if check else [])
    if not items:
        return 0
    cols = min(len(items), 4)
    rows = math.ceil(len(items) / cols)
    col_w = (PAGE_W - 2 * MARGIN_X - (cols - 1) * 18) / cols - 26
    per_row = []
    for r in range(rows):
        chunk = items[r * cols:(r + 1) * cols]
        per_row.append(max(est_lines(t, col_w, 5.9) for t in chunk) * 15.5)
    return sum(per_row) + (rows - 1) * 10 + 14


def panel_html(panel: dict, color_cls="") -> str:
    if not panel:
        return ""
    out = [f'<aside class="panel">']
    if panel.get("title"):
        out.append(f'<div class="panel-t">{esc(panel["title"])}</div>')
    for r in panel.get("rows", []) or []:
        out.append(f'<div class="prow"><div>{inline(r.get("text", ""))}</div>'
                   f'<div class="pval">{inline(r.get("value", ""))}</div></div>')
    for it in panel.get("items", []) or []:
        num = it.get("n")
        b = f'<span class="nb {color_cls}">{esc(num)}</span>' if num is not None else '<span class="nb nb-dot"></span>'
        out.append(f'<div class="pitem">{b}<div>{inline(it.get("text", ""))}</div></div>')
    out.append("</aside>")
    return "".join(out)


def footer(meta: dict, page_no: int, logo: str) -> str:
    name = meta.get("report_name") or f'{meta.get("product", "")} audit'
    return (f'<footer class="foot"><div class="foot-l">{logo}<b>{esc(name)}</b>'
            f'<span>{esc(meta.get("source", ""))}</span></div><div class="foot-n">{page_no:02d}</div></footer>')


# --------------------------------------------------------------------------- #
# slide builders
# --------------------------------------------------------------------------- #

def slide_cover(audit, logo_big) -> str:
    m = audit["meta"]
    findings = audit["findings"]
    stats = audit.get("cover_stats")
    if not stats:
        n_crit = sum(1 for f in findings if f.get("severity") == "critical")
        stats = [{"value": str(len(findings)), "label": "findings"}]
        if n_crit:
            stats.append({"value": str(n_crit), "label": "critical", "tone": "critical"})
    headline = m.get("headline") or f"{len(findings)} findings, each with live proof marked in red."
    return f'''
<section class="slide cover">
  <div class="cover-logo">{logo_big}</div>
  <div class="cover-main">
    <div class="cover-text">
      <div class="kicker kicker-dark">{esc(m.get("kicker", "Product audit"))}</div>
      <h1 class="cover-title">{inline(m["product"])}</h1>
      <div class="cover-head">{inline(headline)}</div>
      <p class="cover-sum">{inline(m.get("summary", ""))}</p>
    </div>
    <div class="cover-stats">{stat_cards(stats, dark=True)}</div>
  </div>
  <div class="cover-foot">{inline(m.get("method", ""))}</div>
</section>'''


def slide_scorecard(audit, chunk, start_idx, total_pages_hint, page_no, logo, page_of) -> str:
    m = audit["meta"]
    findings = audit["findings"]
    counts = {}
    for f in findings:
        counts[f.get("severity", "polish")] = counts.get(f.get("severity", "polish"), 0) + 1
    stats = []
    for sev in SEVERITIES:
        if counts.get(sev):
            stats.append({"value": str(counts[sev]), "label": SEV_PLURAL[sev],
                          "tone": "critical" if sev == "critical" else ""})
    rows = []
    for i, f in enumerate(chunk):
        idx = start_idx + i
        met = f.get("metric") or {}
        rows.append(
            f'<div class="sc-row"><div class="sc-n">{esc(f["_id"])}</div>'
            f'<div class="sc-t">{inline(f.get("short_title") or f["title"])}</div>'
            f'<div class="sc-m"><b>{inline(met.get("value", ""))}</b> <span>{inline(met.get("label", ""))}</span></div>'
            f'<div class="sc-s">{sev_pill(f.get("severity", "polish"))}</div>'
            f'<div class="sc-p">p.{page_of[idx]:02d}</div></div>')
    title = m.get("scorecard_title") or f"{len(findings)} findings, ranked by how badly they mislead"
    return f'''
<section class="slide">
  <header class="hd">
    <div class="hd-l"><div class="kicker">Scorecard</div><h2 class="title">{inline(title)}</h2></div>
    {stat_cards(stats[:4])}
  </header>
  <div class="sc">{"".join(rows)}</div>
  {footer(m, page_no, logo)}
</section>'''


def visual_block(block, top_used, notes_h, color, uid, sev_color_cls) -> str:
    """Lay out shots (+ optional side panel) in the space left on the page."""
    avail_h = PAGE_H - FOOTER_H - top_used - notes_h - 12
    avail_w = PAGE_W - 2 * MARGIN_X
    shots = block.get("shots", []) or []
    panel = block.get("panel")
    layout = block.get("layout") or ("stack" if any(s.get("caption") for s in shots) and len(shots) > 1
                                     and block.get("layout") != "row" else "row")
    panel_w = 280 if panel else 0
    gap = 16
    area_w = avail_w - (panel_w + gap if panel else 0)
    html_shots = []
    if shots:
        if layout == "stack":
            each_h = (avail_h - (len(shots) - 1) * 8) / len(shots) - (18 if shots[0].get("caption") else 0) - 12
            for i, sh in enumerate(shots):
                cap = None
                if sh.get("caption"):
                    n = sh.get("n")
                    cap = (f'<span class="nb {sev_color_cls}">{esc(n)}</span>' if n is not None else "") + esc(sh["caption"])
                h, _, _ = render_shot(sh, area_w - 12, each_h, color, f"{uid}_{i}", cap)
                html_shots.append(h)
            inner = f'<div class="shots shots-stack">{"".join(html_shots)}</div>'
        else:
            n = len(shots)
            cap_h = 18 if any(s.get("caption") for s in shots) else 0
            # distribute width proportionally to aspect ratio so heights match
            ratios = [s["_crop"][2] / s["_crop"][3] for s in shots]
            usable_w = area_w - (n - 1) * gap - 12 * n
            h_fit = min(avail_h - cap_h - 12, usable_w / sum(ratios))
            for i, sh in enumerate(shots):
                cap = None
                if sh.get("caption"):
                    num = sh.get("n")
                    cap = (f'<span class="nb {sev_color_cls}">{esc(num)}</span>' if num is not None else "") + esc(sh["caption"])
                h, _, _ = render_shot(sh, ratios[i] * h_fit, h_fit, color, f"{uid}_{i}", cap)
                html_shots.append(h)
            inner = f'<div class="shots shots-row">{"".join(html_shots)}</div>'
    else:
        inner = ""
    panel_part = panel_html(panel, sev_color_cls) if panel else ""
    return (f'<div class="visual" style="height:{avail_h:.0f}px">'
            f'<div class="visual-main">{inner}</div>{panel_part}</div>')


def header_height(title, has_prompt, has_stats, prompt_text="") -> float:
    title_w = 540 if has_stats else PAGE_W - 2 * MARGIN_X
    lines = est_lines(title, title_w, 15.2)
    h = 24 + 22 + lines * 31 + 6
    if has_prompt:
        h += est_lines(prompt_text, title_w + (0 if has_stats else 0), 6.7) * 15 + 6
    return max(h, 24 + 80 if has_stats else 0) + 14


def slide_finding(audit, f, total, page_no, logo) -> str:
    m = audit["meta"]
    sev = f.get("severity", "polish")
    prompt = f.get("prompt")
    if isinstance(prompt, str):
        prompt = {"label": "Asked", "text": prompt}
    ptxt = prompt.get("text", "") if prompt else ""
    top = header_height(f["title"], bool(prompt), bool(f.get("stats")), ptxt)
    nh = notes_height(f.get("notes"), f.get("check"))
    vis = visual_block(f, top, nh, RED, f'f{f["_id"]}', "")
    prompt_html = (f'<div class="prompt"><span>{esc(prompt.get("label", "Asked"))}</span>{inline(ptxt)}</div>'
                   if prompt else "")
    return f'''
<section class="slide">
  <header class="hd">
    <div class="hd-l">
      <div class="pillrow">{sev_pill(sev)}<span class="count">{esc(f["_id"])} / {total:02d}</span></div>
      <h2 class="title">{inline(f["title"])}</h2>
      {prompt_html}
    </div>
    {stat_cards(f.get("stats"))}
  </header>
  {vis}
  {notes_html(f.get("notes"), f.get("check"))}
  {footer(m, page_no, logo)}
</section>'''


def slide_working(audit, page_no, logo) -> str:
    m = audit["meta"]
    w = audit["working"]
    prompt = w.get("prompt")
    if isinstance(prompt, str):
        prompt = {"label": "Asked", "text": prompt}
    ptxt = prompt.get("text", "") if prompt else ""
    title = w.get("title", "What already works")
    top = header_height(title, bool(prompt), bool(w.get("stats")), ptxt)
    nh = notes_height(w.get("notes"), None)
    stats = [dict(s, tone=s.get("tone", "good")) if i == 0 else s for i, s in enumerate(w.get("stats", []))]
    vis = visual_block(w, top, nh, GREEN, "work", "nb-green")
    prompt_html = (f'<div class="prompt"><span>{esc(prompt.get("label", "Asked"))}</span>{inline(ptxt)}</div>'
                   if prompt else "")
    return f'''
<section class="slide working">
  <header class="hd">
    <div class="hd-l">
      <div class="pillrow"><span class="pill sev-working">Working</span></div>
      <h2 class="title">{inline(title)}</h2>
      {prompt_html}
    </div>
    {stat_cards(stats)}
  </header>
  {vis}
  {notes_html(w.get("notes"), None, "nb-green")}
  {footer(m, page_no, logo)}
</section>'''


def slide_fixes(audit, page_no, logo) -> str:
    m = audit["meta"]
    fx = audit["fixes"]
    items = fx.get("items", [])
    cards = []
    for i, it in enumerate(items, 1):
        closes = it.get("closes") or []
        chip = f'<div class="closes">Closes {esc(", ".join(closes))}</div>' if closes else ""
        cards.append(f'<div class="fix"><div class="fix-n">{i}</div><div class="fix-t">{inline(it.get("title", ""))}</div>'
                     f'<div class="fix-d">{inline(it.get("detail", ""))}</div>{chip}</div>')
    cols = 3 if len(items) in (3, 5, 6, 9) or len(items) > 8 else (4 if len(items) in (4, 7, 8) else max(len(items), 1))
    rows = math.ceil(max(len(items), 1) / cols)
    card_h = {1: 180, 2: 165}.get(rows, 118)
    nt = f'<div class="not-tested">{inline(fx["not_tested"])}</div>' if fx.get("not_tested") else ""
    stat = [fx["stat"]] if fx.get("stat") else []
    return f'''
<section class="slide">
  <header class="hd">
    <div class="hd-l"><div class="kicker">Fix order</div>
      <h2 class="title">{inline(fx.get("title", "Fixes, in the order that removes the most risk"))}</h2></div>
    {stat_cards(stat)}
  </header>
  <div class="fixes" style="grid-template-columns:repeat({cols},1fr);grid-auto-rows:minmax({card_h}px,auto)">{"".join(cards)}</div>
  {nt}
  {footer(m, page_no, logo)}
</section>'''


# --------------------------------------------------------------------------- #
# document
# --------------------------------------------------------------------------- #

CSS = r"""
:root{--ink:#0F1A17;--ink2:#4B5563;--ink3:#8A94A0;--line:#E5E7EB;--bg:#F4F5F7;--red:#E5484D;
--redbg:#FDECEC;--redline:#F3C1C3;--amber:#8A5A00;--amberbg:#FCF3DC;--amberline:#EBCB7A;--green:#16A34A;
--greenbg:#E9F8EF;--greenline:#A7E3BD;--brand:BRAND;--cov1:COV1;--cov2:COV2;
--sans:"Plus Jakarta Sans","Inter",-apple-system,"Segoe UI",system-ui,sans-serif;
--mono:"JetBrains Mono","SF Mono",Menlo,Consolas,monospace}
@page{size:960px 540px;margin:0}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#d9dce0}
body{font-family:var(--sans);color:var(--ink);-webkit-print-color-adjust:exact;print-color-adjust:exact}
.slide{position:relative;width:960px;height:540px;overflow:hidden;background:var(--bg);
  padding:24px 30px 0;margin:0 auto 16px;page-break-after:always;break-after:page;display:flex;flex-direction:column}
@media print{html,body{background:none}.slide{margin:0}}
body.only .slide{display:none;margin:0}body.only .slide.show{display:flex}
body.only{background:none}
code{font-family:var(--mono);font-size:.92em}
.kicker{font-family:var(--mono);font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2);font-weight:600}
.hd{display:flex;justify-content:space-between;align-items:flex-start;gap:24px;flex:none}
.hd-l{min-width:0;flex:1}
.title{font-size:25px;line-height:1.2;letter-spacing:-.02em;font-weight:800;margin-top:6px;max-width:600px}
.pillrow{display:flex;align-items:center;gap:10px}
.count{font-family:var(--mono);font-size:11px;color:var(--ink2);letter-spacing:.06em}
.pill{display:inline-block;font-size:9.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
  padding:4px 10px;border-radius:999px;line-height:1}
.sc .pill{text-transform:none;letter-spacing:.02em;font-weight:600;font-size:9.5px;padding:3px 7px;border-radius:5px}
.sev-critical{background:var(--red);color:#fff}
.sev-major{background:#F97316;color:#fff}
.sev-gap{background:var(--amberbg);color:var(--amber);border:1px solid var(--amberline)}
.sev-minor{background:#EEF2F7;color:#475569;border:1px solid #CBD5E1}
.sev-polish{background:#F0F1F3;color:#4B5563;border:1px solid #D4D7DC}
.sev-working{background:var(--greenbg);color:#15803D;border:1px solid var(--greenline)}
.prompt{font-family:var(--mono);font-size:10.5px;color:var(--ink);margin-top:7px;line-height:1.45;max-width:640px}
.prompt span{color:var(--ink3);text-transform:uppercase;letter-spacing:.12em;font-size:9.5px;margin-right:8px;font-weight:600}
.stats{display:flex;gap:8px;flex:none}
.stat{background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 14px 11px;min-width:96px;max-width:180px;
  box-shadow:0 1px 2px rgba(16,24,40,.04)}
.stat-v{font-family:var(--mono);font-size:21px;font-weight:700;letter-spacing:-.02em;line-height:1.15;white-space:nowrap}
.stat-l{font-size:9.5px;color:var(--ink2);margin-top:3px;line-height:1.3}
.stat.tone-critical{background:var(--redbg);border-color:var(--redline)}.stat.tone-critical .stat-v{color:var(--red)}
.stat.tone-good{background:var(--greenbg);border-color:var(--greenline)}.stat.tone-good .stat-v{color:#15803D}
.stat.tone-warn{background:var(--amberbg);border-color:var(--amberline)}.stat.tone-warn .stat-v{color:var(--amber)}
.visual{display:flex;gap:16px;align-items:center;justify-content:center;margin-top:12px;flex:none}
.visual-main{flex:1;display:flex;justify-content:center;align-items:center;min-width:0;height:100%}
.shots{display:flex;gap:16px;justify-content:center;align-items:center}
.shots-stack{flex-direction:column;gap:8px;align-items:flex-start}
.shot{flex:none}
.shot-cap{font-size:9.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--ink2);
  margin:0 0 5px 2px;display:flex;align-items:center;gap:7px;height:13px}
.shot-frame{padding:6px;border-radius:13px;background:rgba(255,255,255,.75);border:1px solid #E1E4E8;
  box-shadow:0 10px 28px rgba(16,24,40,.10),0 2px 6px rgba(16,24,40,.05)}
.shot-svg{display:block}
.shot-svg .badge text{font:700 10.5px var(--sans);fill:#fff}
.shot-svg .label text{font:600 10px var(--sans);fill:#fff}
.shot-svg .redact-t{font:600 9px var(--mono);fill:#C9CDD2;letter-spacing:.08em}
.panel{width:280px;flex:none;background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px;
  box-shadow:0 6px 20px rgba(16,24,40,.06);align-self:center;max-height:100%;overflow:hidden}
.panel-t{font-size:9.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--ink2);margin-bottom:6px}
.prow{display:flex;justify-content:space-between;gap:12px;font-size:11px;padding:8px 0;border-top:1px solid #F0F1F3;line-height:1.35}
.prow:first-of-type{border-top:0}
.pval{font-family:var(--mono);font-size:10px;color:var(--red);white-space:nowrap}
.pitem{display:flex;gap:9px;font-size:11px;line-height:1.4;padding:8px 0;border-top:1px solid #F0F1F3}
.panel-t + .pitem{border-top:0}
.notes{display:grid;gap:10px 18px;margin-top:auto;margin-bottom:56px;flex:none}
.note{display:flex;gap:8px;font-size:11px;line-height:1.42;color:var(--ink)}
.nb{flex:none;width:17px;height:17px;border-radius:50%;background:var(--red);color:#fff;font-size:9.5px;font-weight:700;
  display:inline-flex;align-items:center;justify-content:center;line-height:1}
.nb-green{background:var(--green)}
.nb-dot{background:#C8CDD3;width:7px;height:7px;margin:5px 5px 0}
.check{flex:none;font-family:var(--mono);font-size:8.5px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;
  border:1px solid #D4D7DC;background:#EEF0F2;color:var(--ink2);border-radius:5px;padding:3px 6px;height:17px}
.foot{position:absolute;left:30px;right:30px;bottom:16px;display:flex;justify-content:space-between;align-items:center;
  font-size:10px;color:var(--ink3)}
.foot-l{display:flex;align-items:center;gap:8px}.foot-l b{color:var(--ink);font-weight:700}
.foot-l svg,.foot-l img{height:14px;width:auto}
.foot-n{font-family:var(--mono)}
/* scorecard */
.sc{margin-top:16px;background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden;
  box-shadow:0 1px 2px rgba(16,24,40,.04);flex:none}
.sc-row{display:grid;grid-template-columns:44px 1fr 300px 120px 44px;align-items:center;height:34px;padding:0 14px;
  border-top:1px solid #EEF0F2;font-size:12px}
.sc-row:first-child{border-top:0}
.sc-n,.sc-p{font-family:var(--mono);font-size:10.5px;color:var(--ink3)}
.sc-p{text-align:right}
.sc-t{font-weight:650;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:16px}
.sc-m{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sc-m b{font-family:var(--mono);font-size:11.5px}.sc-m span{font-size:10px;color:var(--ink2)}
/* cover */
.cover{background:radial-gradient(120% 120% at 0% 0%,var(--cov2) 0%,var(--cov1) 60%);color:#fff;padding:44px 46px}
.cover-logo{height:30px}.cover-logo svg,.cover-logo img{height:30px;width:auto}
.cover-main{display:flex;justify-content:space-between;align-items:center;flex:1;gap:40px}
.cover-text{max-width:520px}
.kicker-dark{color:rgba(255,255,255,.65)}
.cover-title{font-size:52px;line-height:1.05;letter-spacing:-.035em;font-weight:800;margin-top:10px}
.cover-head{font-size:18px;font-weight:600;margin-top:14px;letter-spacing:-.01em}
.cover-sum{font-size:12px;line-height:1.6;color:rgba(255,255,255,.72);margin-top:14px}
.cover-stats .stats{flex-direction:column;gap:10px}
.stats-dark .stat{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);width:220px;max-width:none;
  padding:14px 18px;box-shadow:none}
.stats-dark .stat-v{font-family:var(--sans);font-size:28px;color:#fff}
.stats-dark .stat-l{color:rgba(255,255,255,.72);font-size:10px}
.stats-dark .stat.tone-critical{background:rgba(229,72,77,.12);border-color:rgba(229,72,77,.5)}
.stats-dark .stat.tone-critical .stat-v{color:#FF8A8D}
.cover-foot{font-size:9.5px;color:rgba(255,255,255,.55)}
/* fixes */
.fixes{display:grid;gap:14px;margin-top:22px;flex:none}
.fix{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px;display:flex;flex-direction:column}
.fix-n{font-size:24px;font-weight:700;color:#C3C8CE;line-height:1}
.fix-t{font-size:15px;font-weight:800;letter-spacing:-.015em;margin-top:12px}
.fix-d{font-size:11px;color:var(--ink2);margin-top:6px;line-height:1.45}
.closes{margin-top:auto;align-self:flex-start;font-family:var(--mono);font-size:9.5px;background:#EEF0F2;border-radius:6px;padding:4px 8px}
.fix-d{margin-bottom:14px}
.not-tested{font-size:10.5px;color:var(--ink3);margin-top:12px}
"""

DEFAULT_LOGO = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
                'stroke-linecap="round" stroke-linejoin="round"><path d="M4 12l5 5L20 6"/></svg>')

ONLY_JS = """<script>(function(){var m=location.search.match(/only=(\\d+)/);if(!m)return;
document.body.classList.add('only');var s=document.querySelectorAll('.slide')[+m[1]-1];if(s)s.classList.add('show');})();</script>"""


def build_html(audit: dict, base: Path, offline: bool) -> tuple[str, int]:
    m = audit["meta"]
    theme = m.get("theme", {})
    findings = audit["findings"]
    # order: as given, unless meta.sort == "severity"
    if m.get("sort", "severity") == "severity":
        findings.sort(key=lambda f: SEVERITIES.get(f.get("severity", "polish"), SEVERITIES["polish"])[2])
    for i, f in enumerate(findings, 1):
        f["_id"] = f"{i:02d}"

    logo_file = m.get("logo")
    if logo_file and (base / logo_file).exists():
        logo_small = f'<img src="{data_uri(base / logo_file)}" alt="">'
        logo_big = logo_small
    else:
        brand = theme.get("brand", GREEN)
        logo_small = DEFAULT_LOGO.replace("currentColor", brand)
        logo_big = DEFAULT_LOGO.replace("currentColor", "#fff")

    per_sc = 11
    chunks = [findings[i:i + per_sc] for i in range(0, len(findings), per_sc)] or [[]]
    page = 1
    page_of = {}
    first_finding_page = 1 + len(chunks) + 1
    for i in range(len(findings)):
        page_of[i] = first_finding_page + i

    slides = [slide_cover(audit, logo_big)]
    for ci, chunk in enumerate(chunks):
        page += 1
        slides.append(slide_scorecard(audit, chunk, ci * per_sc, 0, page, logo_small, page_of))
    total = len(findings)
    for f in findings:
        page += 1
        slides.append(slide_finding(audit, f, total, page, logo_small))
    if audit.get("working"):
        page += 1
        slides.append(slide_working(audit, page, logo_small))
    if audit.get("fixes"):
        page += 1
        slides.append(slide_fixes(audit, page, logo_small))

    css = (CSS.replace("BRAND", theme.get("brand", GREEN))
              .replace("COV1", theme.get("cover_from", "#0B2620"))
              .replace("COV2", theme.get("cover_to", "#16463A")))
    fonts = "" if offline else (
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&'
        'family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">')
    title = m.get("report_name") or f'{m["product"]} audit'
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{esc(title)}</title>{fonts}<style>{css}</style></head>'
           f'<body>{"".join(slides)}{ONLY_JS}</body></html>')
    return doc, page


# --------------------------------------------------------------------------- #
# chrome
# --------------------------------------------------------------------------- #

def find_chrome(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "msedge", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    return None


def run_chrome(chrome: str, args: list[str], timeout=120):
    with tempfile.TemporaryDirectory() as prof:
        cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--hide-scrollbars", f"--user-data-dir={prof}", "--run-all-compositor-stages-before-draw",
               "--virtual-time-budget=8000"] + args
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r


def file_url(p: Path) -> str:
    return p.resolve().as_uri()


def render_pdf(chrome: str, html_path: Path, pdf_path: Path) -> bool:
    r = run_chrome(chrome, ["--no-pdf-header-footer", "--print-to-pdf-no-header",
                            f"--print-to-pdf={pdf_path}", file_url(html_path)])
    if not pdf_path.exists():
        sys.stderr.write(r.stderr[-2000:])
        return False
    return True


def render_pngs(chrome: str, html_path: Path, out_dir: Path, pages: int):
    out_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, pages + 1):
        target = out_dir / f"{i:02d}.png"
        run_chrome(chrome, [f"--screenshot={target}", f"--window-size={PAGE_W},{PAGE_H}",
                            "--force-device-scale-factor=1.5", file_url(html_path) + f"?only={i}"])


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #

SKELETON = {
    "meta": {
        "product": "Product name",
        "kicker": "Product audit · Staging · DD Mon YYYY",
        "headline": "N findings, each with live proof marked in red.",
        "summary": "Two sentences: what works, then the most important way it fails.",
        "method": "How numbers were verified, e.g. every figure checked against <independent source>, <date>.",
        "source": "Live captures from <host> · DD Mon YYYY",
        "theme": {"brand": "#16A34A", "cover_from": "#0B2620", "cover_to": "#16463A"}
    },
    "cover_stats": [
        {"value": "0", "label": "scenarios tested"},
        {"value": "0", "label": "findings"},
        {"value": "0", "label": "critical: wrong answers shown as right", "tone": "critical"}
    ],
    "findings": [
        {
            "severity": "critical",
            "title": "Claim-style headline that states the failure",
            "short_title": "Shorter scorecard title",
            "metric": {"value": "4 → 0", "label": "what the number means"},
            "prompt": {"label": "Asked", "text": "exact input you typed"},
            "stats": [
                {"value": "4 → 0", "label": "headline metric", "tone": "critical"},
                {"value": "23", "label": "supporting number"}
            ],
            "shots": [
                {
                    "src": "shots/01-example.png",
                    "crop": [0, 0, 1440, 900],
                    "annotations": [
                        {"type": "box", "rect": [100, 120, 300, 40], "n": 1},
                        {"type": "arrow", "from": [700, 500], "to": [420, 160], "n": 2}
                    ]
                }
            ],
            "notes": [
                {"n": 1, "text": "What marker 1 shows, quoting UI text in “curly quotes”."},
                {"n": 2, "text": "What marker 2 shows."}
            ],
            "check": "Independent verification: source, value, date."
        }
    ],
    "working": {
        "title": "What already works",
        "stats": [{"value": "3 of 3", "label": "something that passed"}],
        "shots": [],
        "notes": [{"n": 1, "text": "A strength worth keeping."}]
    },
    "fixes": {
        "title": "N fixes, in the order that removes the most risk",
        "stat": {"value": "0", "label": "fixes close all critical items"},
        "items": [{"title": "Fix title", "detail": "One line on how.", "closes": ["01"]}],
        "not_tested": "Not tested: areas outside scope."
    }
}


def cmd_init(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    (d / "shots").mkdir(exist_ok=True)
    target = d / "audit.json"
    if target.exists():
        print(f"{target} already exists; not overwriting")
        return 0
    target.write_text(json.dumps(SKELETON, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "evidence-log.md").write_text(
        "# Evidence log\n\n| # | Time | URL / screen | Exact input | Expected | Actual | Screenshot | Verified against |\n"
        "|---|------|--------------|-------------|----------|--------|------------|------------------|\n",
        encoding="utf-8")
    print(f"Created {target}, {d / 'evidence-log.md'} and {d / 'shots'}/")
    return 0


def cmd_check(p: Path):
    try:
        audit, warns = load_audit(p)
    except AuditError as e:
        print(f"ERROR: {e}")
        return 1
    for w in warns:
        print(f"warning: {w}")
    print(f"OK: {len(audit['findings'])} findings, {len(warns)} warnings")
    return 0


def cmd_build(p: Path, out: Path | None, want_pdf: bool, want_png: bool, chrome_arg: str | None, offline: bool):
    try:
        audit, warns = load_audit(p)
    except AuditError as e:
        print(f"ERROR: {e}")
        return 1
    for w in warns:
        print(f"warning: {w}")
    out = out or p.parent
    out.mkdir(parents=True, exist_ok=True)
    doc, pages = build_html(audit, p.parent, offline)
    html_path = out / "report.html"
    html_path.write_text(doc, encoding="utf-8")
    print(f"wrote {html_path} ({pages} pages)")
    if not (want_pdf or want_png):
        return 0
    chrome = find_chrome(chrome_arg)
    if not chrome:
        print("No Chrome/Chromium/Edge found. Open report.html in a browser and Print → Save as PDF "
              "(margins: none, background graphics: on), or pass --chrome PATH / set CHROME_PATH.")
        return 0
    if want_pdf:
        pdf = out / (audit["meta"].get("file_name") or "report.pdf")
        if render_pdf(chrome, html_path, pdf):
            print(f"wrote {pdf}")
        else:
            print("PDF render failed (see stderr above)")
            return 1
    if want_png:
        render_pngs(chrome, html_path, out / "pages", pages)
        print(f"wrote page previews to {out / 'pages'}/  ← open and inspect every page")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init"); a.add_argument("dir", type=Path)
    c = sub.add_parser("check"); c.add_argument("audit", type=Path)
    b = sub.add_parser("build"); b.add_argument("audit", type=Path)
    b.add_argument("--out", type=Path)
    b.add_argument("--png", action="store_true", help="also render pages/NN.png previews")
    b.add_argument("--no-pdf", action="store_true")
    b.add_argument("--chrome", help="path to a Chrome/Chromium/Edge binary")
    b.add_argument("--offline", action="store_true", help="do not link Google Fonts; use system fonts")
    args = ap.parse_args(argv)
    if args.cmd == "init":
        return cmd_init(args.dir)
    if args.cmd == "check":
        return cmd_check(args.audit)
    return cmd_build(args.audit, args.out, not args.no_pdf, args.png, args.chrome, args.offline)


if __name__ == "__main__":
    sys.exit(main())
