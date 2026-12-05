# Windsurf

Windsurf (Cascade) uses rules in `.windsurf/rules/`. The installer copies the
skill into the project and adds a rule with `trigger: model_decision`, so Cascade
pulls it in when you ask for an audit.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh windsurf --project ~/code/my-app
```

Result:

```text
my-app/.windsurf/skills/product-audit/       # the skill
my-app/.windsurf/rules/product-audit.md      # rule pointing at SKILL.md
```

If your Windsurf version supports Agent Skills natively, the skill folder is
picked up directly as well.

## Browser access

Add Playwright MCP in **Windsurf Settings → Cascade → MCP servers**:

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

or use `scripts/capture.py`.

## Use

```text
Audit http://localhost:3000/dashboard using the product-audit rule and produce
the PDF report.
```
