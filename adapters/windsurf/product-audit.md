---
trigger: model_decision
description: Use when asked to audit, QA or review a product or feature and produce an audit report with annotated screenshots.
---

## Product audits

When the user asks to audit, QA, review, red-team or stress-test a product,
feature, staging build or AI assistant, or asks for an audit report with
screenshots:

1. Read `.windsurf/skills/product-audit/SKILL.md` and follow its workflow step by step.
2. Read the files it points to in `.windsurf/skills/product-audit/references/` when the workflow
   reaches them.
3. Build the report with `python3 .windsurf/skills/product-audit/scripts/build_report.py`, and
   inspect every rendered page image before you hand over the PDF.

Every finding needs a screenshot with the evidence boxed in red, a number, and a
source for that number.
