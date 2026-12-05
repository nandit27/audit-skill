# Using the skill

## What you give the agent

| Input | Example | Required |
|-------|---------|----------|
| Target | `https://staging.example.com/screener` | yes |
| Focus | "the AI screener, Stocks and ETFs tabs" | recommended |
| Ground truth | "check prices against the FMP API", "compare with `exports/orders.csv`" | recommended |
| Out of scope | "no mobile, no load testing" | optional |
| Brand | colour `#16A34A`, `logo.svg` | optional |

If something is missing, the agent asks before it starts.

## Example prompts

```text
Audit the AI screener on https://staging.example.com. Check every number against
Financial Modeling Prep. Give me the PDF report.
```

```text
QA the new checkout on http://localhost:3000: coupons, currency switching, and
the order summary. Ground truth is the orders table. Mark everything in red.
```

```text
Red-team our support chatbot at https://help.example.com/chat: wrong answers
shown as right, advice without disclaimers, prompt injection. Report as a PDF.
```

## What you get

```text
audits/acme-screener-2026-11-14/
├── audit.json          # structured findings (re-buildable)
├── evidence-log.md     # every attempt, pass or fail
├── shots/              # raw full-screen screenshots
├── report.html         # self-contained report
├── report.pdf          # the deliverable (16:9 pages)
└── pages/01.png …      # page previews used for the visual self-check
```

Report pages:

1. **Cover**: verdict in one line, a two-sentence summary, three stat cards.
2. **Scorecard**: every finding ranked by severity with one proof number each.
3. **One page per finding**: claim title, the exact input, stat cards, a
   screenshot with red boxes, numbered markers and arrows, notes that match the
   markers, and an independent check.
4. **What already works**: the same layout, in green.
5. **Fix order**: grouped fixes ordered by risk removed, with "Closes 01, 10"
   chips, plus what was not tested.

## Editing the report yourself

Everything is in `audit.json`. Change a title, move a box, re-order fixes, then:

```bash
python3 <skill>/scripts/build_report.py build audits/<dir>/audit.json --png
```

The format is documented in
[`skills/product-audit/references/report-spec.md`](../skills/product-audit/references/report-spec.md).

## Try the example

```bash
python3 skills/product-audit/scripts/build_report.py build \
  skills/product-audit/assets/example/audit.json --out /tmp/audit-demo --png
open /tmp/audit-demo/report.pdf
```
