#!/usr/bin/env python3
"""
capture.py - optional helper: screenshot a page AND get annotation coordinates.

Requires Playwright for Python (`pip install playwright`). It uses your
installed Chrome by default (`--channel chrome`), so `playwright install` is
only needed if you have no Chrome/Edge.

Screenshot + boxes for elements you want to mark:
  python3 capture.py https://app.example.com/screen --out shots/03-stale.png \
      --mark ".last-refresh" --mark-text "Just now" --viewport 1440x900

  Prints JSON and writes shots/03-stale.boxes.json:
  {"image": "shots/03-stale.png", "size": [1440, 900],
   "boxes": [{"query": ".last-refresh", "rect": [1210, 96, 140, 18]}, ...]}
  `rect` is in screenshot pixels: paste it straight into an annotation.

Sign in once, by hand, and reuse the session (the agent never types passwords):
  python3 capture.py https://app.example.com --login --storage auth.json
  python3 capture.py https://app.example.com/x --storage auth.json --out shots/x.png

Run a few steps before the shot:
  --click "text=Stocks" --fill "textarea=Technology stocks with P/E below 25" \
  --press Enter --wait-for ".result-table" --wait 1500
Steps run in the order given.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class StepAction(argparse.Action):
    def __call__(self, parser, ns, values, option_string=None):
        steps = getattr(ns, "steps", None) or []
        steps.append((self.dest, values))
        ns.steps = steps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", type=Path, help="PNG path to write")
    ap.add_argument("--viewport", default="1440x900")
    ap.add_argument("--scale", type=float, default=1.0, help="device scale factor (1 or 2)")
    ap.add_argument("--full-page", action="store_true")
    ap.add_argument("--storage", type=Path, help="storage-state JSON (cookies) to load/save")
    ap.add_argument("--login", action="store_true",
                    help="open a visible browser; you sign in yourself; session saved to --storage")
    ap.add_argument("--channel", default="chrome", help="chrome | msedge | chromium (bundled)")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--mark", action="append", default=[], help="CSS/Playwright selector to measure")
    ap.add_argument("--mark-text", action="append", default=[], help="visible text to measure")
    ap.add_argument("--steps", default=None, help=argparse.SUPPRESS)
    for name in ("click", "fill", "press", "wait_for", "wait", "goto"):
        ap.add_argument(f"--{name.replace('_', '-')}", dest=name, action=StepAction)
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright is not installed: pip install playwright  (then rerun)")

    w, h = (int(x) for x in args.viewport.lower().split("x"))
    with sync_playwright() as p:
        launch = {"headless": not (args.headed or args.login)}
        if args.channel != "chromium":
            launch["channel"] = args.channel
        browser = p.chromium.launch(**launch)
        ctx_kw = {"viewport": {"width": w, "height": h}, "device_scale_factor": args.scale}
        if args.storage and args.storage.exists() and not args.login:
            ctx_kw["storage_state"] = str(args.storage)
        ctx = browser.new_context(**ctx_kw)
        page = ctx.new_page()
        page.goto(args.url, wait_until="networkidle")

        if args.login:
            if not args.storage:
                sys.exit("--login needs --storage FILE")
            input("Sign in in the browser window, then press Enter here to save the session… ")
            ctx.storage_state(path=str(args.storage))
            print(f"saved session to {args.storage}")
            browser.close()
            return

        for kind, val in getattr(args, "steps", None) or []:
            if kind == "click":
                page.click(val)
            elif kind == "fill":
                sel, _, text = val.partition("=")
                page.fill(sel, text)
            elif kind == "press":
                page.keyboard.press(val)
            elif kind == "wait_for":
                page.wait_for_selector(val, timeout=60000)
            elif kind == "wait":
                page.wait_for_timeout(int(val))
            elif kind == "goto":
                page.goto(val, wait_until="networkidle")

        if not args.out:
            sys.exit("--out is required")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(args.out), full_page=args.full_page)

        scroll = page.evaluate("() => [window.scrollX, window.scrollY]") if args.full_page else [0, 0]
        s = args.scale
        boxes = []
        queries = [(q, page.locator(q)) for q in args.mark] + \
                  [(f"text={t}", page.get_by_text(t, exact=False)) for t in args.mark_text]
        for q, loc in queries:
            n = loc.count()
            if n == 0:
                boxes.append({"query": q, "rect": None, "note": "not found"})
            for i in range(min(n, 5)):
                bb = loc.nth(i).bounding_box()
                if not bb:
                    continue
                boxes.append({"query": q, "index": i, "rect": [
                    round((bb["x"] + scroll[0]) * s), round((bb["y"] + scroll[1]) * s),
                    round(bb["width"] * s), round(bb["height"] * s)]})
        size = page.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]") \
            if args.full_page else [w, h]
        result = {"image": str(args.out), "size": [round(size[0] * s), round(size[1] * s)], "url": page.url,
                  "boxes": boxes}
        args.out.with_suffix(".boxes.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        if args.storage:
            ctx.storage_state(path=str(args.storage))
        browser.close()


if __name__ == "__main__":
    main()
