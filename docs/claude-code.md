# Claude Code (and Claude apps)

Claude Code loads skills from `SKILL.md` folders and picks this one when your
request matches its description ("audit", "QA", "audit report with
screenshots"…). You can also call it by name: `/product-audit`.

## Install

### Option A: plugin marketplace (easiest to update)

Inside Claude Code:

```text
/plugin marketplace add nandit27/audit-skill
/plugin install product-audit@product-audit
```

### Option B: copy the skill folder

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh claude                 # personal: ~/.claude/skills/product-audit
./install.sh claude --project ~/code/my-app   # project: my-app/.claude/skills/product-audit
```

Commit the project copy so your whole team gets it.

### Claude.ai and Claude Desktop

Zip the skill folder and upload it under **Settings → Capabilities → Skills**:

```bash
cd skills && zip -r product-audit.zip product-audit
```

PDF rendering there depends on whether the code sandbox has Chromium. If it
doesn't, the skill still produces `report.html`, which you can print to PDF.

## Browser access

The audit needs a browser Claude can drive. Any of these work:

- **Claude in Chrome** extension, or the desktop app's built-in browser
- **Playwright MCP**: `claude mcp add playwright -- npx @playwright/mcp@latest`
- **Chrome DevTools MCP**: `claude mcp add chrome-devtools -- npx chrome-devtools-mcp@latest`
- The bundled `scripts/capture.py` (`pip install playwright`)

For apps behind a login, sign in yourself in that browser before asking for the
audit. With `capture.py`, run it once with `--login --storage auth.json`.

## Use

```text
Audit the search feature on https://staging.example.com. Check prices against
the public API at https://api.example.com. Give me the PDF report.
```

See [usage.md](usage.md) for more prompts and what to expect.

## Tips

- Allow `python3` and Chrome in your permission settings to avoid repeated
  prompts while the report is built.
- Ask Claude to "show me page 4" during review; it renders `pages/04.png`.
