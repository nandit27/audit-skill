# Report spec: `audit.json` and writing rules

The builder turns one `audit.json` into a 960x540 (16:9) slide report. Paths
inside it (screenshots, logo) are relative to the JSON file.
`assets/example/audit.json` is a complete, working example.

## Contents

1. Page sequence
2. `meta`
3. `cover_stats`
4. `findings[]`
5. `working`
6. `fixes`
7. Writing rules
8. Layout limits

---

## 1. Page sequence

| Page | Source | Content |
|------|--------|---------|
| 1. Cover | `meta`, `cover_stats` | Product, one-line verdict, 2-sentence summary, 3 stat cards, method line |
| 2. Scorecard | `findings` | Every finding ranked: number, short title, proof metric, severity, page. 11 rows per page |
| 3+. Findings | `findings[]` | One page each: severity pill, `NN / total`, claim title, prompt, stat cards, annotated shots, numbered notes, check |
| n-1. What works | `working` | Same layout in green |
| n. Fix order | `fixes` | Numbered fix cards with "Closes 01, 10" chips and a "Not tested" line |

Findings are sorted by severity (`critical`, `major`, `gap`, `minor`, `polish`)
and numbered `01`, `02`… after sorting. Set `meta.sort` to `"none"` to keep your
order.

## 2. `meta`

```json
"meta": {
  "product": "AI Screener",                                   // required; cover title
  "kicker": "Product audit · Staging · 14 Nov 2026",          // small caps line above the title
  "headline": "11 shortfalls, each with live proof marked in red.",
  "summary": "It translates plain English into filters well. It then searches only 100 instruments…",
  "method": "Every number checked against <source>, last close 13 Nov 2026.",
  "source": "Live captures from staging.example.com · 14 Nov 2026",   // page footer
  "report_name": "AI Screener audit",                         // footer + HTML title (default "<product> audit")
  "scorecard_title": "Eleven shortfalls, ranked by how badly they mislead",
  "logo": "logo.svg",                                         // optional, PNG/JPEG/SVG
  "theme": {"brand": "#16A34A", "cover_from": "#0B2620", "cover_to": "#16463A"},
  "sort": "severity",                                         // or "none"
  "file_name": "Acme-Screener-Audit.pdf"                      // default report.pdf
}
```

## 3. `cover_stats`

Two or three cards: scope tested, findings, critical count. Mark the most
important with `"tone": "critical"`.

```json
"cover_stats": [
  {"value": "16", "label": "prompts tested across Stocks, ETFs and Bonds"},
  {"value": "11", "label": "shortfalls found"},
  {"value": "6",  "label": "critical: wrong answers shown as right", "tone": "critical"}
]
```

## 4. `findings[]`

```json
{
  "severity": "critical",
  "title": "Typed follow-ups forget every earlier filter",
  "short_title": "Typed follow-ups forget everything",
  "metric": {"value": "4 → 0", "label": "earlier filters kept"},
  "prompt": {"label": "Follow-up", "text": "now keep only the ones with dividend yield above 2%"},
  "stats": [
    {"value": "4 → 0", "label": "earlier filters kept", "tone": "critical"},
    {"value": "23", "label": "matches, from every sector"},
    {"value": "0", "label": "ROE columns in a list “sorted by ROE”"}
  ],
  "layout": "row",
  "shots": [
    {"src": "shots/04-followup.png", "crop": [0, 60, 1440, 760],
     "caption": "optional caption above the shot", "n": 1,
     "annotations": [{"type": "box", "rect": [180, 250, 280, 80], "n": 1}]}
  ],
  "panel": {"title": "Five prompts, one answer",
            "rows":  [{"text": "Top 5 stocks by market cap", "value": "no criteria found"}],
            "items": [{"n": 4, "text": "Chat history stops at 30 conversations."}]},
  "notes": [{"n": 1, "text": "Typed into the box labelled “Refine this screen”."}],
  "check": "FMP: APP closed at 409.10 on 13 Nov, trailing P/E 27.44. It fails the filter."
}
```

| Field | Required | Notes |
|-------|----------|-------|
| `severity` | yes | `critical`, `major`, `gap`, `minor`, `polish` |
| `title` | yes | A claim, under 60 characters ideally; `\n` forces a line break |
| `short_title` | no | Scorecard row; defaults to `title` |
| `metric` | recommended | Scorecard proof: `value` is monospace, `label` is small text |
| `prompt` | no | The exact input. A plain string becomes `{"label": "Asked"}` |
| `stats` | recommended | 1 to 4 cards; first is the headline metric with `"tone": "critical"`. Tones: `critical`, `warn`, `good` |
| `shots` | yes | 1 to 3 screenshots. See `annotation-guide.md` |
| `layout` | no | `row` (side by side, default) or `stack` (vertical, with captions; good for "Rough edges") |
| `panel` | no | Right-hand card: `rows` (label → red mono value) and/or `items` (numbered list) |
| `notes` | yes if markers | Numbered explanations, matched to markers. A note without `n` gets a grey dot |
| `check` | recommended | Independent verification, shown with a CHECK tag |

## 5. `working`

Same fields as a finding minus `severity` and `metric`; markers and badges are
green, and the first stat card is green.

## 6. `fixes`

```json
"fixes": {
  "title": "Six fixes, in the order that removes the most risk",
  "stat": {"value": "4", "label": "fixes close all 6 critical items"},
  "items": [
    {"title": "Screen the full universe", "detail": "Or show “screened X of Y” next to the count.", "closes": ["01", "10"]}
  ],
  "not_tested": "Not tested: the Mutual Funds tab, Save screen, mobile layout, load, backend security."
}
```

Three to eight items fit; six is ideal (two rows of three).

## 7. Writing rules

Voice: plain, specific, unemotional. The screenshots carry the drama.

- **Title = the claim.** "Stale prices let through stocks that no longer
  qualify." Not "Data freshness issues".
- **Lead with the consequence** for the user, not the internal cause.
- **One metric per finding**, as a comparison: `A → B`, `N of M`, `X vs Y`,
  `N sessions`. The same metric appears in the scorecard and the first stat card.
- **Quote the UI exactly** in curly quotes: “Last Refresh: Just now”.
- **Notes are facts about the marked element**, 6 to 25 words, one or two lines.
  Start with what's visible ("Title says…", "Only filter left:…").
- **The check line names the source, value and date.**
- **Numbers**: keep the product's precision, write units, use thin formatting
  ("₹50,000 crore", "$5.3B", "12 sessions").
- **No blame, no speculation** about causes unless you can show them.
- **Cover headline**: "N shortfalls, each with live proof marked in red."
  Summary: one sentence on what works, one on how it fails.
- **Fix titles are imperatives**: "Carry filters across typed turns".
- **Always include "Not tested".** It defines the report's limits honestly.

## 8. Layout limits

| Element | Limit |
|---------|-------|
| Stat cards per page | 4 |
| Screenshots per finding | 3 |
| Markers per screenshot | 5 |
| Notes per finding | 5 (move extras to a panel) |
| Panel rows/items | about 6 |
| Scorecard rows per page | 11 (more spill onto extra pages) |
| Title length | 60 characters ideal, 75 max |

`build_report.py check` warns about most of these.
