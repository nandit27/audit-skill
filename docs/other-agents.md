# Other agents (Cline, Roo Code, Aider, opencode, Zed, Amp, Goose…)

The skill is plain Markdown plus two Python scripts, so any agent that can read
files and run shell commands can use it.

## If the agent supports Agent Skills

Most do now, through the shared `.agents/skills` folder:

```bash
./install.sh agents --project ~/code/my-app     # my-app/.agents/skills/product-audit
./install.sh agents                             # ~/.agents/skills/product-audit
```

## If it reads AGENTS.md (or a similar rules file)

1. `./install.sh agents --project ~/code/my-app`
2. Append [`adapters/generic/AGENTS-snippet.md`](../adapters/generic/AGENTS-snippet.md)
   to `my-app/AGENTS.md` (or `.clinerules`, `CONVENTIONS.md`, etc.).

## If it has neither

Start the conversation with:

```text
Read .agents/skills/product-audit/SKILL.md and follow it to audit <url>.
```

## Requirements

| Need | Why | Fallback |
|------|-----|----------|
| Python 3.9+ | `build_report.py` (standard library only) | none |
| Chrome, Chromium, Edge or Brave | HTML → PDF and page previews | open `report.html` and Print → Save as PDF |
| A browser the agent can drive | screenshots | `scripts/capture.py` with `pip install playwright` |

Set `CHROME_PATH` if the browser is somewhere unusual.
