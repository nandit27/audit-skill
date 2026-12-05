# Gemini CLI

Newer Gemini CLI releases can load Agent Skills (`SKILL.md` folders). Check your
version's docs for the exact folder; `.gemini/skills/` (project) and
`~/.gemini/skills/` (personal) are the usual locations. The installer also adds
a short pointer to `GEMINI.md`, so the skill works even where skills aren't
supported yet.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh gemini --project ~/code/my-app
```

This copies the skill to `my-app/.gemini/skills/product-audit` and appends
[`adapters/gemini/GEMINI-snippet.md`](../adapters/gemini/GEMINI-snippet.md) to
`my-app/GEMINI.md`.

Personal install: `./install.sh gemini` (copies to `~/.gemini/skills`; add the
snippet to `~/.gemini/GEMINI.md` yourself if needed).

## Browser access

Add Playwright MCP to `~/.gemini/settings.json`:

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

or use `scripts/capture.py`.

## Use

```text
Run a product audit of https://staging.example.com/search following the
product-audit skill, and build the PDF.
```
