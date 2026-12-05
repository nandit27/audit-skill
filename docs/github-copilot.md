# GitHub Copilot (VS Code agent mode, Copilot CLI, cloud agent)

Copilot supports Agent Skills in `.github/skills/` (repository) and
`~/.copilot/skills/` (personal). It also reads `.claude/skills/` and
`.agents/skills/` in a repository.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh copilot --project ~/code/my-app    # my-app/.github/skills/product-audit
./install.sh copilot                            # ~/.copilot/skills/product-audit
```

The GitHub CLI also has a `gh skill` command (public preview) that can install
skills from a repository; see `gh skill --help` for its current syntax.

## Without skills support

Append [`adapters/copilot/copilot-instructions-snippet.md`](../adapters/copilot/copilot-instructions-snippet.md)
to `.github/copilot-instructions.md`, and copy the skill to
`.github/skills/product-audit`.

## Browser access

- **VS Code**: add Playwright MCP to `.vscode/mcp.json`:

  ```json
  { "servers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
  ```

- **Copilot cloud agent**: it ships with Playwright MCP for localhost. Audit an
  app the agent can start inside its environment, or allow-list your staging host
  in the agent's firewall settings.
- **Copilot CLI**: use `scripts/capture.py` or add an MCP server with `/mcp add`.

## Use

```text
Audit the onboarding flow at http://localhost:5173 with the product-audit skill
and attach the PDF report.
```
