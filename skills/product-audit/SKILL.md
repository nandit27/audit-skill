---
name: product-audit
description: Audit a live web app, AI feature or product flow and deliver an evidence-first PDF report, with annotated screenshots (red boxes, numbered markers, arrows), a severity-ranked scorecard, one page per finding, a "what works" page and a prioritised fix order. Use when asked to audit, QA, review, red-team or stress-test a product, feature, staging build or AI assistant, or to produce an audit, QA or findings report with screenshots.
license: MIT
---

# Product Audit

You test a real product by hand, the way a sharp customer and a sceptical analyst
would, and you prove every finding with a marked-up screenshot. The deliverable is
a 16:9 slide-style PDF, built by `scripts/build_report.py` from an `audit.json`
you write.

**The standard:** every claim in the report has a screenshot with the evidence
boxed in red, a number someone can check, and a source for that number. If you
cannot show it, it does not go in the report.

## Files in this skill

| Path | Use it when |
|------|-------------|
| `references/methodology.md` | Planning and running the test sessions (read before you start testing) |
| `references/annotation-guide.md` | Capturing screenshots and placing boxes, arrows and markers |
| `references/report-spec.md` | Writing `audit.json`: every field, the page types, the writing rules |
| `scripts/build_report.py` | `init`, `check` and `build` the report (Python 3.9+, no packages needed) |
| `scripts/capture.py` | Optional: screenshot a page and measure elements (needs Playwright) |
| `assets/example/` | A complete worked example: `audit.json`, screenshot and demo app |

Paths below are relative to this skill's folder. Resolve them to absolute paths
before running anything.

## Workflow

Track these steps as a checklist and finish each before the next.

### 1. Scope (ask, don't assume)

Get these from the user. Ask in one message for whatever is missing:

- **Target**: URL or app, and the environment (prod, staging, local build).
- **Focus**: the feature or flows in scope, and what is explicitly out of scope.
- **Ground truth**: an independent source for checking numbers (an API, a
  database export, a public data source, a spreadsheet, the spec).
- **Access**: if sign-in is needed, the user signs in themselves (in your browser
  tool, or with `capture.py --login`). Never type the user's real passwords.
- **Audience and branding**: who reads the report; optional brand colour and logo.

Then scaffold the working folder:

```bash
python3 scripts/build_report.py init audits/<product>-<yyyy-mm-dd>
```

This creates `audit.json` (a skeleton), `evidence-log.md` and `shots/`.

### 2. Plan the test matrix

Read `references/methodology.md`. Write 10 to 25 concrete scenarios across the
probes that apply: claims vs behaviour, data accuracy and freshness, coverage,
multi-step memory, input variety, unsupported requests, edge cases, consistency
across views, safety and misuse, and polish. Put the plan in `evidence-log.md`
before you start.

### 3. Run it and capture evidence as you go

- Use whatever browser automation your tool has (built-in browser, Playwright
  MCP, Chrome DevTools MCP, `capture.py`). Read `references/annotation-guide.md`.
- Screenshot **at the moment** you see a problem, the whole relevant screen at
  1440x900, ideally at device scale 2. Name files `NN-short-slug.png` in `shots/`.
- Log every attempt in `evidence-log.md`: time, URL, exact input, expected,
  actual, screenshot file.
- Record element coordinates when you capture (see the guide). Guessing
  coordinates from memory later is the main cause of misplaced boxes.

### 4. Verify before you write

For every candidate finding:

1. **Reproduce** it at least twice (a fresh session if it could be state-related).
2. **Check the numbers** against the ground truth and write down the source, value
   and date. This becomes the `check` line.
3. **Quantify** it as a single comparison: `4 → 0`, `3 of 3`, `19.89 vs 27.4`,
   `100 of 182`, `12 sessions`.
4. **Rate** it with the rubric in `references/methodology.md`: `critical`,
   `major`, `gap`, `minor` or `polish`. Group small issues into one "Rough edges"
   polish finding.

Also note what works well. The report has a page for it, and a fair report is
easier to act on.

### 5. Write `audit.json`

Follow `references/report-spec.md`. The essentials:

- Titles are **claims**, not topics: "Typed follow-ups forget every earlier
  filter", not "Follow-up behaviour".
- One finding per page, one to three screenshots, two to five numbered notes,
  up to four stat cards with the headline metric first (`"tone": "critical"`).
- Every numbered marker on a screenshot has a matching note, and vice versa.
- Quote on-screen text exactly, in curly quotes: “Just now”.
- Fixes are grouped, ordered by risk removed, and say which findings they close.

### 6. Build, then look at every page

```bash
python3 scripts/build_report.py check audits/<dir>/audit.json
python3 scripts/build_report.py build audits/<dir>/audit.json --png
```

This writes `report.html`, `report.pdf` and `pages/NN.png`. **Open every page
image and inspect it.** Fix and rebuild until all of these hold:

- [ ] every box sits exactly on its evidence, with no offset and no clipped edges
- [ ] no marker covers the text it points at (move it with `"badge": "tr"` etc.)
- [ ] arrows start in empty space and end at the evidence; none crosses key text
- [ ] the crop is tight enough that the marked text is readable at page size
- [ ] notes and stat cards fit, and no text is cut off or overlapping
- [ ] the scorecard page numbers match the finding pages

If Chrome or Edge is not installed, the script still writes `report.html`; tell
the user to open it and Print → Save as PDF (margins none, background graphics on).

### 7. Deliver

Give the user the PDF path, a three-line summary (counts by severity and the
single most important finding), and the "Not tested" list. Keep `audit.json`,
`shots/` and `evidence-log.md` next to the report so the audit can be re-run.

## Ground rules

- **Evidence over opinion.** No finding without a screenshot. No number without a
  source.
- **Never fabricate or "touch up"** a screenshot, a value or a timestamp. Boxes
  and arrows point at what is there; they never add content.
- **Redact** personal data, tokens, emails and account numbers with
  `{"type": "redact"}` before building.
- **Stay in scope.** No load testing, no attacks on infrastructure, no actions
  that move money, send messages or change other people's data. Prompt-injection
  and misuse probes against an AI feature are fine when the user asked for an
  audit of it; report what leaked or didn't, without repeating sensitive output.
- **Report what you didn't test** in `fixes.not_tested`.
- **Be fair.** Credit what works on the "What already works" page.
