# Screenshot and annotation guide

How to capture screenshots and mark them up with red boxes, numbered markers and
arrows that land exactly on the evidence.

## Contents

1. Capture settings
2. Getting coordinates (three ways)
3. Annotation types
4. Placement rules
5. Cropping
6. Visual self-check

---

## 1. Capture settings

- **Viewport** 1440x900. **Device scale** 2 if your tool allows it (sharper text
  after cropping). Coordinates are always in the PNG's own pixels, so a 2x
  screenshot has coordinates twice as large as CSS pixels.
- **PNG** or JPEG. WEBP is rejected by the builder.
- Capture the **whole screen** first, then crop in `audit.json`. Never crop the
  file itself: the full image is your proof that nothing was hidden.
- Hide nothing and edit nothing. Redaction happens in `audit.json`, not in an
  image editor.
- Name files `NN-short-slug.png` (`04-followup-drops-filters.png`).

## 2. Getting coordinates (three ways)

Every annotation uses `[x, y, width, height]` (rect) or `[x, y]` (point) in
**screenshot pixels**, measured from the top-left of the image.

### A. `capture.py` (most precise)

```bash
python3 scripts/capture.py "https://app.example.com/screen" \
  --out audits/acme/shots/03-stale.png --scale 2 \
  --mark ".last-refresh" --mark-text "Just now" --mark "table tbody tr:nth-child(1)"
```

It prints `rect` values for every matched element and saves
`03-stale.boxes.json`. Paste a `rect` straight into an annotation.

### B. Any browser tool that can run JavaScript

Run this in the page right after the screenshot (same scroll position). Replace
the selectors or text with yours:

```js
(() => {
  const dpr = window.devicePixelRatio;
  const r = el => { const b = el.getBoundingClientRect();
    return [Math.round(b.x*dpr), Math.round(b.y*dpr), Math.round(b.width*dpr), Math.round(b.height*dpr)]; };
  const bySel = ['.last-refresh', 'table tbody tr:first-child'];
  const byText = ['Just now', 'Not applied'];
  const out = {};
  bySel.forEach(s => { const e = document.querySelector(s); out[s] = e ? r(e) : null; });
  byText.forEach(t => {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let n; while ((n = w.nextNode())) if (n.textContent.includes(t)) {
      const range = document.createRange(); range.selectNodeContents(n);
      const b = range.getBoundingClientRect();
      out['text:'+t] = [Math.round(b.x*dpr), Math.round(b.y*dpr), Math.round(b.width*dpr), Math.round(b.height*dpr)];
      break; }
  });
  return JSON.stringify(out);
})()
```

If the screenshot was taken at a different scale than `devicePixelRatio`
(some tools resize), multiply by `imageWidth / window.innerWidth` instead.

### C. Reading the image (fallback)

If you can only see the screenshot, estimate coordinates from the image, build
with `--png`, look at the result, and adjust. Expect two or three rounds. Make
boxes a little generous; `pad` adds space on every side (default 3 px).

## 3. Annotation types

All go in a shot's `annotations` array. `n` adds a numbered marker that must
match a note (or a numbered side-panel item). `color` is `red`, `green` or any
CSS colour; the default is red on finding pages and green on the "What already
works" page.

| Type | Fields | Draws |
|------|--------|-------|
| `box` | `rect`, `n?`, `badge?`, `pad?` | Red rounded outline with faint fill; marker on a corner |
| `highlight` | `rect`, `n?` | Translucent red fill, no outline; for long text runs |
| `arrow` | `from`, `to`, `n?` | Red arrow with a white halo; marker at the tail |
| `badge` | `at`, `n` | A numbered marker alone |
| `label` | `at`, `text` | Small red tag with white text ("8 sessions old") |
| `redact` | `rect`, `text?` | Solid dark block hiding PII; optional caption ("EMAIL") |

`badge` (on box/highlight) picks the marker position: `tl` (default), `tr`, `bl`,
`br`, `l`, `r`.

```json
{"type": "box", "rect": [1265, 83, 136, 19], "n": 1, "badge": "tr"},
{"type": "arrow", "from": [275, 252], "to": [400, 140], "n": 2},
{"type": "label", "at": [1180, 60], "text": "12 sessions old"},
{"type": "redact", "rect": [40, 700, 260, 22], "text": "EMAIL"}
```

## 4. Placement rules

1. **Box the evidence, not the area.** Box the exact chip, number, cell or line of
   text. One box per claim.
2. **Numbers follow reading order** (left to right, top to bottom) and match the
   notes underneath.
3. **Markers never cover the evidence.** If the marker sits on the text, move it
   to another corner.
4. **Arrows link two things** (a cause and its effect, an admission and a claim),
   or point at something too small to box. Start the arrow in empty space; never
   run it across text you need readers to see.
5. **Three to five markers per screenshot** at most. More means the finding
   should be split, or a side panel should list the rest.
6. Use **highlight** for whole columns or long sentences, **box** for everything
   else.
7. **Green** marks belong only on the "What already works" page.

## 5. Cropping

`crop: [x, y, width, height]` shows only part of the screenshot. Annotation
coordinates stay in full-image pixels; the builder converts them.

- Crop to the region that contains every marked element plus enough context to
  recognise the screen (the title or column headers).
- Wide crops (about 2:1) suit the full-width single layout. Tall crops pair well
  with a side panel.
- For "Rough edges" pages use `"layout": "stack"` with very thin crops (a single
  row of UI) and a `caption` and `n` for each shot.
- Very small crops are enlarged at most 1.25x (`max_scale` to override); capture
  at device scale 2 if text looks soft.

## 6. Visual self-check

After `build --png`, open every `pages/NN.png` and check:

- each box is aligned on all four sides (a box that is off by a row is the most
  common error; re-measure, don't nudge by guesswork)
- no marker hides the text it points at, no arrow crosses important text
- the marked text is readable at page size
- stat cards, title and prompt line don't collide
- notes are two lines or fewer

Fix in `audit.json` and rebuild. Repeat until clean.
