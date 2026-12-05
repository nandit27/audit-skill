# Cursor

Recent Cursor versions support Agent Skills. They're discovered from
`.cursor/skills/` (project), `~/.cursor/skills/` (personal), and also from
`.agents/skills/`, `.claude/skills/` and `.codex/skills/`, so a copy installed
for Claude Code or Codex works too.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh cursor --project ~/code/my-app     # my-app/.cursor/skills/product-audit
./install.sh cursor                             # ~/.cursor/skills/product-audit
```

Run it from Agent chat by typing `/` and picking **product-audit**, or just ask
for an audit.

## Older Cursor (rules only)

If your version doesn't list skills:

1. Copy `skills/product-audit` to `my-app/.cursor/skills/product-audit`.
2. Copy [`adapters/cursor/product-audit.mdc`](../adapters/cursor/product-audit.mdc)
   to `my-app/.cursor/rules/product-audit.mdc`.

The rule is "Agent Requested": Cursor attaches it when the request is about an
audit, and it tells the agent to follow `SKILL.md`.

## Browser access

Use Cursor's built-in browser tools if enabled, or add Playwright MCP in
**Settings → MCP**:

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

The bundled `scripts/capture.py` works from Cursor's terminal as well.

## Use

```text
Use the product-audit skill on https://staging.example.com/reports.
Compare totals with exports/2026-11.csv. Produce the PDF.
```
