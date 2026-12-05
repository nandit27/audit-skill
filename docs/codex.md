# OpenAI Codex (CLI, IDE extension, app)

Codex reads Agent Skills from `.agents/skills` folders: in the current directory
and its parents up to the repository root, and in `~/.agents/skills` for
personal skills. It follows symlinks.

## Install

```bash
git clone https://github.com/nandit27/audit-skill
cd audit-skill
./install.sh codex                              # ~/.agents/skills/product-audit
./install.sh codex --project ~/code/my-app      # my-app/.agents/skills/product-audit
```

Restart Codex if the skill doesn't show up. Check with `/skills`, or mention it
explicitly: `$product-audit`.

## Browser access

Codex needs a way to open pages and take screenshots:

- **Playwright MCP** in `~/.codex/config.toml`:

  ```toml
  [mcp_servers.playwright]
  command = "npx"
  args = ["@playwright/mcp@latest"]
  ```

- or the bundled `scripts/capture.py` (`pip install playwright`), which works
  in any shell-capable agent.

Codex's sandbox may block network access or launching Chrome. If PDF rendering
fails, allow the command when prompted, or run the `build` step yourself:

```bash
python3 .agents/skills/product-audit/scripts/build_report.py build audits/<dir>/audit.json --png
```

## Use

```text
$product-audit Audit the checkout flow on http://localhost:3000. Ground truth is
the orders table in our dev database. PDF report please.
```

## Without skills support

For older versions, append [`adapters/generic/AGENTS-snippet.md`](../adapters/generic/AGENTS-snippet.md)
to your `AGENTS.md` and copy the skill folder to `.agents/skills/product-audit`.
