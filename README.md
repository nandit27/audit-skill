# Product Audit skill

An Agent Skill that makes your AI coding agent audit a live product the way a
sharp customer and a sceptical analyst would, then hand you a **report where
every finding is proven by a screenshot marked up in red**.

![Example finding page](examples/preview.png)

Works with **Claude Code, OpenAI Codex, Cursor, GitHub Copilot, Gemini CLI,
Windsurf** and any agent that can read Markdown and run Python.

## What the report looks like

A 16:9 PDF ([sample](examples/sample-report.pdf)) with:

| Page | What's on it |
|------|--------------|
| Cover | One-line verdict, two-sentence summary, three headline numbers |
| Scorecard | Every finding ranked by severity, each with one proof number |
| One page per finding | Claim-style title, the exact input, stat cards, **annotated screenshots** (red boxes, numbered markers, arrows, labels, redactions), numbered notes and an independent **check** |
| What already works | Same layout, in green |
| Fix order | Grouped fixes, ordered by risk removed, with "Closes 01, 10" chips and a "Not tested" line |

## How it works

1. **Scope**: the agent asks for the target, focus, ground-truth source and access.
2. **Plan**: 10 to 25 scenarios across ten probes (claims vs behaviour, data
   accuracy and freshness, coverage, memory, input variety, unsupported requests,
   consistency, safety, polish) plus extra probes for AI features.
3. **Test and capture**: full-screen screenshots at the moment of failure, with
   element coordinates recorded for precise boxes.
4. **Verify**: reproduce twice, check numbers against an independent source,
   quantify as `4 → 0` / `3 of 3` / `19.89 vs 27.4`, rate severity.
5. **Write** `audit.json`, **build** the PDF, then **inspect every rendered page**
   and fix misplaced boxes before handing it over.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh <tool> [--project DIR] [--link]
```

| Tool | Command | Installs to | Guide |
|------|---------|-------------|-------|
| Claude Code | `./install.sh claude` | `~/.claude/skills/` | [docs/claude-code.md](docs/claude-code.md) |
| OpenAI Codex | `./install.sh codex` | `~/.agents/skills/` | [docs/codex.md](docs/codex.md) |
| Cursor | `./install.sh cursor --project .` | `.cursor/skills/` | [docs/cursor.md](docs/cursor.md) |
| GitHub Copilot | `./install.sh copilot --project .` | `.github/skills/` | [docs/github-copilot.md](docs/github-copilot.md) |
| Gemini CLI | `./install.sh gemini --project .` | `.gemini/skills/` + `GEMINI.md` | [docs/gemini-cli.md](docs/gemini-cli.md) |
| Windsurf | `./install.sh windsurf --project .` | `.windsurf/skills/` + rule | [docs/windsurf.md](docs/windsurf.md) |
| Others | `./install.sh agents` | `~/.agents/skills/` | [docs/other-agents.md](docs/other-agents.md) |

Claude Code users can also install it as a plugin:

```text
/plugin marketplace add nandit27/audit-skill
/plugin install product-audit@product-audit
```

## Requirements

- **Python 3.9+** (the report builder uses only the standard library)
- **Chrome, Chromium, Edge or Brave** for PDF output (otherwise you get
  `report.html` to print yourself)
- A **browser the agent can drive** for screenshots: your tool's built-in
  browser, Playwright MCP, Chrome DevTools MCP, or the bundled
  `scripts/capture.py` (`pip install playwright`)

## Use

```text
Audit the AI search on https://staging.example.com. Check totals against
exports/orders.csv. Give me the PDF report.
```

More prompts and the output layout: [docs/usage.md](docs/usage.md).

## Try it without an agent

```bash
python3 skills/product-audit/scripts/build_report.py build \
  skills/product-audit/assets/example/audit.json --out /tmp/audit-demo --png
```

## Repository layout

```text
skills/product-audit/          # the skill (this is what gets installed)
├── SKILL.md                   # workflow the agent follows
├── references/
│   ├── methodology.md         # test matrix, verification, severity rubric
│   ├── annotation-guide.md    # screenshots, coordinates, boxes/arrows/markers
│   └── report-spec.md         # audit.json format and writing rules
├── scripts/
│   ├── build_report.py        # init | check | build  → HTML, PDF, page PNGs
│   └── capture.py             # optional Playwright capture + element boxes
└── assets/example/            # worked example (demo app, screenshot, audit.json)
adapters/                      # rule/instruction files for tools without skills
docs/                          # per-tool install and usage guides
.claude-plugin/                # Claude Code plugin + marketplace manifests
install.sh
```

## Safety

The skill tells the agent to never type your real passwords (you sign in
yourself), never fabricate or alter evidence, redact personal data, stay in the
agreed scope, and avoid actions that move money, send messages or change other
people's data. Review any skill before installing it, including this one.

## License

MIT. See [LICENSE](LICENSE).
